from src.core.config import get_settings

settings = get_settings()

# pagination
DEFAULT_LIMIT = 100
MAX_LIMIT = 1000

# order status
ORDER_STATUS_PENDING = "pending"
ORDER_STATUS_PROCESSED = "processed"
ORDER_STATUS_CANCELLED = "cancelled"

VALID_ORDER_STATUSES = [
    ORDER_STATUS_PENDING,
    ORDER_STATUS_PROCESSED,
    ORDER_STATUS_CANCELLED
]