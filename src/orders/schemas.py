from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator, ConfigDict


class OrderItemSchema(BaseModel):
    name: str = Field(..., min_length=1)
    quantity: int = Field(..., gt=0)
    price: float = Field(..., gt=0)


class OrderCreateSchema(BaseModel):
    order_id: str = Field(..., min_length=1)
    vendor_id: str = Field(..., min_length=1)
    items: List[OrderItemSchema] = Field(..., min_length=1)
    priority: bool = Field(default=False)
    
    address_line1: str = Field(..., min_length=1)
    address_line2: Optional[str] = None
    city: str = Field(..., min_length=1)
    state: str = Field(..., min_length=1)
    postal_code: str = Field(..., min_length=5, max_length=10)
    country: str = Field(..., min_length=1)
    
    @field_validator('address_line1', 'city', 'state', 'country')
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Cannot be empty')
        return v.strip()
    
    @field_validator('postal_code')
    @classmethod
    def validate_postal_code(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError('Cannot be empty')
        cleaned = v.replace(' ', '').replace('-', '')
        if not cleaned.isalnum():
            raise ValueError('Must contain only letters and numbers')
        return v.strip()


class OrderResponseSchema(BaseModel):
    id: Optional[int] = None
    order_id: str
    vendor_id: str
    items: List[OrderItemSchema]
    priority: bool = False
    status: str = "pending"
    
    address_line1: str
    address_line2: Optional[str] = None
    city: str
    state: str
    postal_code: str
    country: str
    
    created_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None
    
    model_config = ConfigDict(from_attributes=True)


class OrderSummarySchema(BaseModel):
    total_orders: int
    total_items: int
    total_priority_orders: int


class OrderStatusSchema(BaseModel):
    status: str


class OrderFilterSchema(BaseModel):
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    priority: Optional[bool] = None
    status: Optional[str] = None