from typing import Optional
from datetime import datetime

from fastapi import Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_async_session
from src.core.dependencies import rate_limiter
from src.core.exceptions import RateLimitException
from src.orders.service import OrderService
from src.orders.config import DEFAULT_LIMIT, MAX_LIMIT
from src.orders.exceptions import InvalidDateRangeException


async def get_order_service(
    session: AsyncSession = Depends(get_async_session)
) -> OrderService:
    return OrderService(session)


async def check_vendor_rate_limit(
    vendor_id: str,
    request: Request
) -> None:
    if not await rate_limiter.check_rate_limit(f"vendor:{vendor_id}"):
        raise RateLimitException(
            detail=f"Rate limit exceeded for vendor {vendor_id}. "
                   f"Max {rate_limiter.max_requests} orders per "
                   f"{rate_limiter.window.seconds // 60} minute(s)."
        )


class PaginationParams:
    def __init__(
        self,
        limit: int = Query(DEFAULT_LIMIT, ge=1, le=MAX_LIMIT),
        offset: int = Query(0, ge=0)
    ):
        self.limit = limit
        self.offset = offset


class DateRangeParams:
    def __init__(
        self,
        start_date: Optional[datetime] = Query(None),
        end_date: Optional[datetime] = Query(None)
    ):
        self.start_date = start_date
        self.end_date = end_date
        
        if start_date and end_date and start_date > end_date:
            raise InvalidDateRangeException()


class OrderFilterParams:
    def __init__(
        self,
        priority: Optional[bool] = Query(None),
        status: Optional[str] = Query(None),
        pagination: PaginationParams = Depends(),
        date_range: DateRangeParams = Depends()
    ):
        self.priority = priority
        self.status = status
        self.limit = pagination.limit
        self.offset = pagination.offset
        self.start_date = date_range.start_date
        self.end_date = date_range.end_date


OrderServiceDep = Depends(get_order_service)