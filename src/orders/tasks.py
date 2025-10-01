import asyncio
import logging
from typing import List

from src.core.database import async_session_maker
from src.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Bounded queue to prevent memory spikes
order_queue: asyncio.Queue = asyncio.Queue(maxsize=1000)


async def process_order_task(order_id: str, vendor_id: str) -> None:
    """Process one order inside a short DB session."""
    async with async_session_maker() as session:
        from src.orders.service import OrderService
        from src.orders.repository import OrderRepository

        repository = OrderRepository(session)

        # Idempotency: skip if already not pending
        order = await repository.get_by_order_and_vendor(order_id, vendor_id)
        if not order or order.status != "pending":
            return

        updated = await repository.try_acquire_processing_lock(order_id, vendor_id)
        if not updated:
            return

        await session.commit()

        try:
            service = OrderService(session)
            await service.process_order(order_id, vendor_id)
            await session.commit()
        except Exception:
            await repository.rollback_processing_lock(order_id, vendor_id)
            await session.commit()
            raise


async def order_processor_worker(worker_id: str) -> None:
    logger.info(f"worker {worker_id} started")
    try:
        while True:
            order_data = await order_queue.get()
            try:
                await process_order_task(order_data['order_id'], order_data['vendor_id'])
            finally:
                order_queue.task_done()
    except asyncio.CancelledError:
        logger.info(f"worker {worker_id} cancelled")


async def start_background_workers(num_workers: int = None) -> List[asyncio.Task]:
    if num_workers is None:
        num_workers = settings.worker_concurrency

    tasks: List[asyncio.Task] = []
    for i in range(num_workers):
        task = asyncio.create_task(order_processor_worker(f"worker-{i}"), name=f"worker-{i}")
        tasks.append(task)
    logger.info(f"started {num_workers} workers")
    return tasks


async def stop_background_workers(tasks: List[asyncio.Task]) -> None:
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    logger.info("workers stopped")