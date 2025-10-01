from typing import List, Dict, Any, Optional
from datetime import datetime, timezone

from src.orders.models import Order
from src.orders.schemas import (
    OrderCreateSchema, 
    OrderResponseSchema, 
    OrderItemSchema,
    OrderSummarySchema
)


class OrderSerializer:
    @staticmethod
    def from_create_schema(schema: OrderCreateSchema) -> Dict[str, Any]:
        return {
            "order_id": schema.order_id,
            "vendor_id": schema.vendor_id,
            "items": [item.model_dump() for item in schema.items],
            "priority": schema.priority,
            "address_line1": schema.address_line1,
            "address_line2": schema.address_line2,
            "city": schema.city,
            "state": schema.state,
            "postal_code": schema.postal_code,
            "country": schema.country,
            "status": "pending",
            "created_at": datetime.now(timezone.utc)
        }
    
    @staticmethod
    def to_response_schema(order: Order) -> OrderResponseSchema:
        items = [OrderItemSchema(**item) for item in order.items]
        
        return OrderResponseSchema(
            id=order.id,
            order_id=order.order_id,
            vendor_id=order.vendor_id,
            items=items,
            priority=order.priority,
            status=order.status,
            address_line1=order.address_line1,
            address_line2=order.address_line2,
            city=order.city,
            state=order.state,
            postal_code=order.postal_code,
            country=order.country,
            created_at=order.created_at,
            processed_at=order.processed_at
        )
    
    @staticmethod
    def to_response_list(orders: List[Order]) -> List[OrderResponseSchema]:
        return [OrderSerializer.to_response_schema(order) for order in orders]
    
    @staticmethod
    def calculate_summary(orders: List[Order]) -> OrderSummarySchema:
        total_orders = len(orders)
        total_items = sum(len(order.items) for order in orders)
        total_priority_orders = sum(1 for order in orders if order.priority)
        
        return OrderSummarySchema(
            total_orders=total_orders,
            total_items=total_items,
            total_priority_orders=total_priority_orders
        )


class OrderFilterSerializer:
    @staticmethod
    def build_filter_dict(
        vendor_id: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
        priority: Optional[bool] = None,
        status: Optional[str] = None
    ) -> Dict[str, Any]:
        filters = {"vendor_id": vendor_id}
        
        if priority is not None:
            filters["priority"] = priority
            
        if status is not None:
            filters["status"] = status
            
        filters["start_date"] = start_date
        filters["end_date"] = end_date
        
        return filters