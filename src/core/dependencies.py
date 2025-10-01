from typing import AsyncGenerator, Optional
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
import asyncio

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import get_async_session
from src.core.config import get_settings
from src.core.exceptions import RateLimitException

settings = get_settings()


class RateLimiter:
    def __init__(self, max_requests: int, window_minutes: int):
        self.max_requests = max_requests
        self.window = timedelta(minutes=window_minutes)
        self.requests = defaultdict(deque)
        self._lock = asyncio.Lock()
    
    async def check_rate_limit(self, key: str) -> bool:
        async with self._lock:
            now = datetime.now(timezone.utc)
            request_times = self.requests[key]
            
            # clean old requests
            while request_times and request_times[0] < now - self.window:
                request_times.popleft()
            
            if len(request_times) >= self.max_requests:
                return False
            
            request_times.append(now)
            return True


rate_limiter = RateLimiter(
    max_requests=settings.rate_limit_max_requests,
    window_minutes=settings.rate_limit_window_minutes
)


async def check_rate_limit(
    request: Request,
    vendor_id: Optional[str] = None
) -> None:
    key = vendor_id if vendor_id else request.client.host
    
    if not await rate_limiter.check_rate_limit(key):
        raise RateLimitException(
            detail=f"Rate limit exceeded. Max {settings.rate_limit_max_requests} "
                   f"requests per {settings.rate_limit_window_minutes} minute(s)."
        )


AsyncSessionDep = Depends(get_async_session)
RateLimitDep = Depends(check_rate_limit)