from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from datetime import timezone

from sqlalchemy import select, func, and_, or_, desc, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.orders.models import Order
from src.core.exceptions import ConflictException, NotFoundException


class OrderRepository:
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def create(self, order_data: Dict[str, Any]) -> Order:
        try:
            order = Order(**order_data)
            
            self.session.add(order)
            await self.session.flush()
            await self.session.refresh(order)
            return order
        except IntegrityError as e:
            raise ConflictException(
                f"Order {order_data['order_id']} for vendor {order_data['vendor_id']} already exists"
            )
    
    async def get_by_id(self, order_id: int) -> Optional[Order]:
        stmt = select(Order).where(Order.id == order_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_by_order_id(self, order_id: str) -> Optional[Order]:
        stmt = select(Order).where(Order.order_id == order_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_by_vendor_id(
        self,
        vendor_id: str,
        *,
        limit: int = 100,
        offset: int = 0,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        priority: Optional[bool] = None,
        status: Optional[str] = None
    ) -> List[Order]:
        stmt = select(Order).where(Order.vendor_id == vendor_id)
        
        if start_date:
            stmt = stmt.where(Order.created_at >= start_date)
        if end_date:
            stmt = stmt.where(Order.created_at <= end_date)
        if priority is not None:
            stmt = stmt.where(Order.priority == priority)
        if status:
            stmt = stmt.where(Order.status == status)
        
        # sort by priority first, then newest
        stmt = stmt.order_by(
            Order.priority.desc(),
            Order.created_at.desc()
        ).limit(limit).offset(offset)
        
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_summary_by_vendor_id(self, vendor_id: str) -> Dict[str, int]:
        # total orders
        total_orders_stmt = select(func.count(Order.id)).where(
            Order.vendor_id == vendor_id
        )
        total_orders_result = await self.session.execute(total_orders_stmt)
        total_orders = total_orders_result.scalar() or 0
        
        # priority orders
        priority_orders_stmt = select(func.count(Order.id)).where(
            and_(
                Order.vendor_id == vendor_id,
                Order.priority == True
            )
        )
        priority_orders_result = await self.session.execute(priority_orders_stmt)
        total_priority_orders = priority_orders_result.scalar() or 0
        
        # count items
        orders_stmt = select(Order.items).where(Order.vendor_id == vendor_id)
        orders_result = await self.session.execute(orders_stmt)
        all_items = orders_result.scalars().all()
        total_items = sum(len(items) for items in all_items)
        
        return {
            "total_orders": total_orders,
            "total_items": total_items,
            "total_priority_orders": total_priority_orders
        }
    
    async def update_status(
        self, 
        order_id: str, 
        vendor_id: str, 
        status: str,
        processed_at: Optional[datetime] = None
    ) -> Order:
        stmt = select(Order).where(
            and_(
                Order.order_id == order_id,
                Order.vendor_id == vendor_id
            )
        )
        result = await self.session.execute(stmt)
        order = result.scalar_one_or_none()
        
        if not order:
            raise NotFoundException(
                f"Order {order_id} for vendor {vendor_id} not found"
            )
        
        order.status = status
        if processed_at:
            order.processed_at = processed_at
            
        await self.session.flush()
        await self.session.refresh(order)
        
        return order
    
    async def exists(self, order_id: str, vendor_id: str) -> bool:
        stmt = select(func.count(Order.id)).where(
            and_(
                Order.order_id == order_id,
                Order.vendor_id == vendor_id
            )
        )
        result = await self.session.execute(stmt)
        count = result.scalar()
        return count > 0
    
    async def get_by_order_and_vendor(self, order_id: str, vendor_id: str) -> Optional[Order]:
        """Get order by order_id and vendor_id combination"""
        stmt = select(Order).where(
            and_(
                Order.order_id == order_id,
                Order.vendor_id == vendor_id
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def try_acquire_processing_lock(self, order_id: str, vendor_id: str) -> bool:
        """Atomically acquire processing lock by updating status to 'processing'"""
        stmt = (
            update(Order)
            .where(
                and_(
                    Order.order_id == order_id,
                    Order.vendor_id == vendor_id,
                    Order.status == "pending"  # Only if still pending
                )
            )
            .values(status="processing", processed_at=datetime.now(timezone.utc))
        )
        result = await self.session.execute(stmt)
        return result.rowcount > 0
    
    async def rollback_processing_lock(self, order_id: str, vendor_id: str) -> bool:
        """Roll back processing lock by setting status back to pending"""
        stmt = (
            update(Order)
            .where(
                and_(
                    Order.order_id == order_id,
                    Order.vendor_id == vendor_id,
                    Order.status == "processing"
                )
            )
            .values(status="pending", processed_at=None)
        )
        result = await self.session.execute(stmt)
        return result.rowcount > 0
    
    async def get_stuck_orders(self, timeout_minutes: int = 10) -> List[Order]:
        """Find orders stuck in 'processing' status for too long"""
        cutoff_time = datetime.utcnow() - timedelta(minutes=timeout_minutes)
        stmt = select(Order).where(
            and_(
                Order.status == "processing",
                Order.processed_at < cutoff_time
            )
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_pending_orders(self, limit: int = 100) -> List[Order]:
        """Get pending orders that need processing"""
        stmt = (
            select(Order)
            .where(Order.status == "pending")
            .order_by(Order.priority.desc(), Order.created_at.asc())
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())