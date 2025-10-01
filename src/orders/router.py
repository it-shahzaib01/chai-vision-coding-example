from typing import List

from fastapi import APIRouter, Depends, status, Request

from src.orders.schemas import (
    OrderCreateSchema,
    OrderResponseSchema,
    OrderSummarySchema,
    OrderStatusSchema
)
from src.orders.dependencies import (
    OrderServiceDep,
    OrderFilterParams,
    check_vendor_rate_limit
)
from src.orders.service import OrderService

router = APIRouter(
    prefix="/orders",
    tags=["orders"]
)


@router.post(
    "/",
    response_model=OrderResponseSchema,
    status_code=status.HTTP_201_CREATED
)
async def create_order(
    order: OrderCreateSchema,
    request: Request,
    service: OrderService = OrderServiceDep
) -> OrderResponseSchema:
    # rate limit check
    await check_vendor_rate_limit(order.vendor_id, request)
    
    return await service.create_order(order)


@router.get(
    "/{vendor_id}",
    response_model=List[OrderResponseSchema]
)
async def get_vendor_orders(
    vendor_id: str,
    filters: OrderFilterParams = Depends(),
    service: OrderService = OrderServiceDep
) -> List[OrderResponseSchema]:
    return await service.get_vendor_orders(
        vendor_id=vendor_id,
        limit=filters.limit,
        offset=filters.offset,
        start_date=filters.start_date,
        end_date=filters.end_date,
        priority=filters.priority,
        status=filters.status
    )


@router.get(
    "/summary/{vendor_id}",
    response_model=OrderSummarySchema
)
async def get_vendor_summary(
    vendor_id: str,
    service: OrderService = OrderServiceDep
) -> OrderSummarySchema:
    return await service.get_vendor_summary(vendor_id)


@router.get(
    "/status/{order_id}",
    response_model=OrderStatusSchema
)
async def get_order_status(
    order_id: str,
    service: OrderService = OrderServiceDep
) -> OrderStatusSchema:
    return await service.get_order_status(order_id)