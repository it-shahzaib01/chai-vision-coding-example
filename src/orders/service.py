from typing import List, Optional
from datetime import datetime, timezone
import asyncio
import logging

from sqlalchemy.ext.asyncio import AsyncSession

from src.orders.repository import OrderRepository
from src.orders.schemas import (
    OrderCreateSchema,
    OrderResponseSchema,
    OrderSummarySchema,
    OrderStatusSchema
)
from src.orders.serializers import OrderSerializer
from src.core.exceptions import NotFoundException, InternalServerException, ConflictException

logger = logging.getLogger(__name__)

VALID_STATUS_TRANSITIONS = {
    "pending": ["processing", "cancelled"],
    "processing": ["processed", "pending", "failed"],
    "processed": [],
    "cancelled": [],  
    "failed": ["pending"]
}


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = OrderRepository(session)
    
    async def create_order(
        self, 
        order_data: OrderCreateSchema,
        background_tasks=None
    ) -> OrderResponseSchema:
        if await self.repository.exists(order_data.order_id, order_data.vendor_id):
            raise ConflictException(
                f"Order {order_data.order_id} for vendor {order_data.vendor_id} already exists"
            )

        # convert to dict
        order_dict = OrderSerializer.from_create_schema(order_data)
        
        # save to db
        order = await self.repository.create(order_dict)
        
        if background_tasks:
            background_tasks.add_task(self.process_order, order.order_id, order.vendor_id)
        else:
            await self._queue_for_processing(order.order_id, order.vendor_id)
        
        logger.info(f"Order created: {order.order_id}")
        
        return OrderSerializer.to_response_schema(order)
    
    async def get_vendor_orders(
        self,
        vendor_id: str,
        *,
        limit: int = 100,
        offset: int = 0,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        priority: Optional[bool] = None,
        status: Optional[str] = None
    ) -> List[OrderResponseSchema]:
        orders = await self.repository.get_by_vendor_id(
            vendor_id=vendor_id,
            limit=limit,
            offset=offset,
            start_date=start_date,
            end_date=end_date,
            priority=priority,
            status=status
        )
        
        return OrderSerializer.to_response_list(orders)
    
    async def get_vendor_summary(self, vendor_id: str) -> OrderSummarySchema:
        summary_data = await self.repository.get_summary_by_vendor_id(vendor_id)
        return OrderSummarySchema(**summary_data)
    
    async def get_order_status(self, order_id: str) -> OrderStatusSchema:
        order = await self.repository.get_by_order_id(order_id)
        
        if not order:
            raise NotFoundException(f"Order {order_id} not found")
        
        return OrderStatusSchema(status=order.status)
    
    async def process_order(self, order_id: str, vendor_id: str) -> None:
        """Process a single order."""
        try:
            # Load and validate current status
            order = await self.repository.get_by_order_and_vendor(order_id, vendor_id)
            if not order:
                raise NotFoundException(f"Order {order_id} not found")
            
            if order.status != "processing":
                logger.warning(f"Order {order_id} status is {order.status}, expected 'processing'")
                return  # Already processed or invalid state
            
            await asyncio.sleep(2)
            
            # Mark processed
            await self.repository.update_status(
                order_id=order_id,
                vendor_id=vendor_id,
                status="processed",
                processed_at=datetime.now(timezone.utc)
            )
            
            logger.info(f"Order processed: {order_id}")
            
        except Exception as e:
            logger.error(f"Error processing order {order_id}: {str(e)}")
            
            # Try to update status to failed
            try:
                await self.repository.update_status(
                    order_id=order_id,
                    vendor_id=vendor_id,
                    status="failed",
                    processed_at=datetime.now(timezone.utc)
                )
            except Exception as status_update_error:
                logger.error(f"Failed to update status for failed order {order_id}: {status_update_error}")
            
            raise
    
    def validate_status_transition(self, current_status: str, new_status: str) -> bool:
        """Validate if status transition is allowed"""
        return new_status in VALID_STATUS_TRANSITIONS.get(current_status, [])
    
    async def _queue_for_processing(self, order_id: str, vendor_id: str) -> None:
        """Push to in-memory queue with a timeout."""
        from src.orders.tasks import order_queue
        
        try:
            await asyncio.wait_for(
                order_queue.put({
                    'order_id': order_id,
                    'vendor_id': vendor_id
                }),
                timeout=5.0
            )
            logger.info(f"Queued order {order_id} for processing")
            
        except asyncio.TimeoutError:
            logger.error(f"Queue timeout - order {order_id} could not be queued")
            raise InternalServerException(
                "Order created but could not be queued for processing. "
            )
        except Exception as e:
            logger.error(f"Failed to queue order {order_id}: {str(e)}")
            raise InternalServerException(
                "Order created but processing queue unavailable. "
            )