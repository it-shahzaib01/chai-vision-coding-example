from src.core.exceptions import (
    BaseAPIException,
    BadRequestException,
    ConflictException,
    NotFoundException
)


class OrderNotFoundException(NotFoundException):
    def __init__(self, order_id: str, vendor_id: str = None):
        if vendor_id:
            detail = f"Order {order_id} for vendor {vendor_id} not found"
        else:
            detail = f"Order {order_id} not found"
        super().__init__(detail=detail)


class DuplicateOrderException(ConflictException):
    def __init__(self, order_id: str, vendor_id: str):
        detail = f"Order {order_id} for vendor {vendor_id} already exists"
        super().__init__(detail=detail)


class InvalidOrderStatusException(BadRequestException):
    def __init__(self, status: str, valid_statuses: list):
        detail = f"Invalid status '{status}'. Valid: {', '.join(valid_statuses)}"
        super().__init__(detail=detail)


class InvalidDateRangeException(BadRequestException):
    def __init__(self):
        super().__init__(detail="End date must be after start date")