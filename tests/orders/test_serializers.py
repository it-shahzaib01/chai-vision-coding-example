"""
Tests for order serializers.
"""
import pytest
from datetime import datetime, timezone

from src.orders.models import Order
from src.orders.schemas import OrderCreateSchema, OrderItemSchema
from src.orders.serializers import OrderSerializer, OrderFilterSerializer


class TestOrderSerializer:
    """Test cases for OrderSerializer."""
    
    def test_from_create_schema(self, sample_order_data):
        """Test converting OrderCreateSchema to dict."""
        schema = OrderCreateSchema(**sample_order_data)
        
        result = OrderSerializer.from_create_schema(schema)
        
        assert result["order_id"] == sample_order_data["order_id"]
        assert result["vendor_id"] == sample_order_data["vendor_id"]
        assert result["status"] == "pending"
        assert "created_at" in result
        assert isinstance(result["items"], list)
        assert len(result["items"]) == 2
        assert result["items"][0]["name"] == "Test Item 1"
    
    def test_to_response_schema(self, create_test_order):
        """Test converting Order model to OrderResponseSchema."""
        result = OrderSerializer.to_response_schema(create_test_order)
        
        assert result.id == create_test_order.id
        assert result.order_id == create_test_order.order_id
        assert result.vendor_id == create_test_order.vendor_id
        assert result.status == create_test_order.status
        assert isinstance(result.items, list)
        assert len(result.items) == len(create_test_order.items)
        assert all(isinstance(item, OrderItemSchema) for item in result.items)
    
    def test_to_response_list(self, test_session):
        """Test converting list of Order models to list of schemas."""
        # Create test orders
        orders = [
            Order(
                order_id=f"LIST-{i}",
                vendor_id="TEST-VENDOR",
                items=[{"name": f"Item {i}", "quantity": 1, "price": 10.0}],
                priority=i % 2 == 0,
                status="pending",
                address_line1="Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
            for i in range(3)
        ]
        
        result = OrderSerializer.to_response_list(orders)
        
        assert len(result) == 3
        assert all(r.order_id == f"LIST-{i}" for i, r in enumerate(result))
    
    def test_calculate_summary(self, test_session):
        """Test calculating order summary."""
        orders = [
            Order(
                order_id="SUM-1",
                vendor_id="TEST-VENDOR",
                items=[
                    {"name": "Item1", "quantity": 2, "price": 10.0},
                    {"name": "Item2", "quantity": 1, "price": 20.0}
                ],
                priority=True,
                status="pending",
                address_line1="Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            ),
            Order(
                order_id="SUM-2",
                vendor_id="TEST-VENDOR",
                items=[{"name": "Item3", "quantity": 3, "price": 15.0}],
                priority=False,
                status="pending",
                address_line1="Test Ave",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            ),
            Order(
                order_id="SUM-3",
                vendor_id="TEST-VENDOR",
                items=[{"name": "Item4", "quantity": 1, "price": 5.0}],
                priority=True,
                status="pending",
                address_line1="Test Blvd",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
        ]
        
        summary = OrderSerializer.calculate_summary(orders)
        
        assert summary.total_orders == 3
        assert summary.total_items == 4 
        assert summary.total_priority_orders == 2


class TestOrderFilterSerializer:
    """Test cases for OrderFilterSerializer."""
    
    def test_build_filter_dict_basic(self):
        """Test building basic filter dictionary."""
        result = OrderFilterSerializer.build_filter_dict(
            vendor_id="TEST-VENDOR"
        )
        
        assert result["vendor_id"] == "TEST-VENDOR"
        assert result["start_date"] is None
        assert result["end_date"] is None
        assert "priority" not in result
        assert "status" not in result
    
    def test_build_filter_dict_with_all_filters(self):
        """Test building filter dictionary with all parameters."""
        start_date = datetime.now(timezone.utc)
        end_date = datetime.now(timezone.utc)
        
        result = OrderFilterSerializer.build_filter_dict(
            vendor_id="TEST-VENDOR",
            start_date=start_date,
            end_date=end_date,
            priority=True,
            status="pending"
        )
        
        assert result["vendor_id"] == "TEST-VENDOR"
        assert result["start_date"] == start_date
        assert result["end_date"] == end_date
        assert result["priority"] is True
        assert result["status"] == "pending"
