from datetime import datetime
from typing import List, Dict, Any

from sqlalchemy import (
    Column, String, Integer, DateTime, Boolean, 
    JSON, UniqueConstraint, Index, func
)
from sqlalchemy.orm import Mapped

from src.core.database import Base


class Order(Base):
    __tablename__ = "order"
    
    id: Mapped[int] = Column(Integer, primary_key=True, index=True)
    order_id: Mapped[str] = Column(String(255), nullable=False)
    vendor_id: Mapped[str] = Column(String(255), nullable=False, index=True)
    
    items: Mapped[Dict[str, Any]] = Column(JSON, nullable=False)
    priority: Mapped[bool] = Column(Boolean, default=False, nullable=False)
    status: Mapped[str] = Column(String(50), default="pending", nullable=False)
    
    # address
    address_line1: Mapped[str] = Column(String(500), nullable=False)
    address_line2: Mapped[str] = Column(String(500), nullable=True)
    city: Mapped[str] = Column(String(200), nullable=False)
    state: Mapped[str] = Column(String(200), nullable=False)
    postal_code: Mapped[str] = Column(String(20), nullable=False)
    country: Mapped[str] = Column(String(200), nullable=False)
    
    created_at: Mapped[datetime] = Column(
        DateTime(timezone=True), 
        server_default=func.now(), 
        nullable=False
    )
    processed_at: Mapped[datetime] = Column(
        DateTime(timezone=True), 
        nullable=True
    )
    
    __table_args__ = (
        UniqueConstraint('order_id', 'vendor_id', name='order_vendor_uc'),
        Index('idx_vendor_created', 'vendor_id', 'created_at'),
        Index('idx_vendor_priority_created', 'vendor_id', 'priority', 'created_at'),
        Index('idx_status', 'status'),
    )
    
    def __repr__(self) -> str:
        return f"<Order(id={self.id}, order_id={self.order_id}, vendor_id={self.vendor_id})>"