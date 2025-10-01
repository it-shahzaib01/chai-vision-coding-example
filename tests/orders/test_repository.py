"""
Tests for order repository.
"""
import pytest
from datetime import datetime, timedelta, timezone
from sqlalchemy.exc import IntegrityError

from src.orders.repository import OrderRepository
from src.orders.models import Order
from src.core.exceptions import ConflictException, NotFoundException


class TestOrderRepository:
    """Test cases for OrderRepository."""
    
    @pytest.mark.asyncio
    async def test_create_order(self, test_session, sample_order_data):
        """Test creating an order."""
        repo = OrderRepository(test_session)
        
        order = await repo.create(sample_order_data)
        
        assert order.id is not None
        assert order.order_id == sample_order_data["order_id"]
        assert order.vendor_id == sample_order_data["vendor_id"]
        assert order.status == "pending"
        assert order.created_at is not None
    
    @pytest.mark.asyncio
    async def test_create_duplicate_order_raises_conflict(self, test_session, sample_order_data):
        """Test creating duplicate order raises ConflictException."""
        repo = OrderRepository(test_session)
        
        # Create first order
        await repo.create(sample_order_data)
        
        # Try to create duplicate
        with pytest.raises(ConflictException) as exc_info:
            await repo.create(sample_order_data)
        
        assert "already exists" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_get_by_id(self, test_session, create_test_order):
        """Test getting order by database ID."""
        repo = OrderRepository(test_session)
        
        order = await repo.get_by_id(create_test_order.id)
        
        assert order is not None
        assert order.id == create_test_order.id
        assert order.order_id == create_test_order.order_id
    
    @pytest.mark.asyncio
    async def test_get_by_order_id(self, test_session, create_test_order):
        """Test getting order by business order ID."""
        repo = OrderRepository(test_session)
        
        order = await repo.get_by_order_id(create_test_order.order_id)
        
        assert order is not None
        assert order.order_id == create_test_order.order_id
    
    @pytest.mark.asyncio
    async def test_get_by_vendor_id_with_sorting(self, test_session):
        """Test getting orders by vendor ID with proper sorting."""
        repo = OrderRepository(test_session)
        vendor_id = "SORT-TEST-VENDOR"
        
        # Create orders with different priorities and dates
        orders_data = [
            {"order_id": "SORT-1", "priority": False, "created_at": datetime.now(timezone.utc) - timedelta(hours=3)},
            {"order_id": "SORT-2", "priority": True, "created_at": datetime.now(timezone.utc) - timedelta(hours=2)},
            {"order_id": "SORT-3", "priority": False, "created_at": datetime.now(timezone.utc) - timedelta(hours=1)},
            {"order_id": "SORT-4", "priority": True, "created_at": datetime.now(timezone.utc)},
        ]
        
        for data in orders_data:
            order = Order(
                order_id=data["order_id"],
                vendor_id=vendor_id,
                items=[{"name": "Test", "quantity": 1, "price": 10.0}],
                priority=data["priority"],
                address_line1="Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
            order.created_at = data["created_at"]
            test_session.add(order)
        
        await test_session.flush()
        
        # Get orders
        orders = await repo.get_by_vendor_id(vendor_id)
        
        assert len(orders) == 4
        # Check sorting: priority first, then newest
        assert orders[0].order_id == "SORT-4"  # Priority + newest
        assert orders[1].order_id == "SORT-2"  # Priority + older
        assert orders[2].order_id == "SORT-3"  # No priority + newer
        assert orders[3].order_id == "SORT-1"  # No priority + oldest
    
    @pytest.mark.asyncio
    async def test_get_by_vendor_id_with_filters(self, test_session):
        """Test getting orders with various filters."""
        repo = OrderRepository(test_session)
        vendor_id = "FILTER-TEST-VENDOR"
        
        # Create test orders
        now = datetime.now(timezone.utc)
        orders_data = [
            {"order_id": "FILTER-1", "priority": True, "status": "pending", "created_at": now - timedelta(days=2)},
            {"order_id": "FILTER-2", "priority": False, "status": "processed", "created_at": now - timedelta(days=1)},
            {"order_id": "FILTER-3", "priority": True, "status": "pending", "created_at": now},
        ]
        
        for data in orders_data:
            order = Order(
                order_id=data["order_id"],
                vendor_id=vendor_id,
                items=[{"name": "Test", "quantity": 1, "price": 10.0}],
                priority=data["priority"],
                status=data["status"],
                address_line1="Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
            order.created_at = data["created_at"]
            test_session.add(order)
        
        await test_session.flush()
        
        # Test priority filter
        priority_orders = await repo.get_by_vendor_id(vendor_id, priority=True)
        assert len(priority_orders) == 2
        assert all(o.priority for o in priority_orders)
        
        # Test status filter
        pending_orders = await repo.get_by_vendor_id(vendor_id, status="pending")
        assert len(pending_orders) == 2
        assert all(o.status == "pending" for o in pending_orders)
        
        # Test date range filter
        recent_orders = await repo.get_by_vendor_id(
            vendor_id,
            start_date=now - timedelta(days=1, hours=12),
            end_date=now + timedelta(hours=1)
        )
        assert len(recent_orders) == 2
    
    @pytest.mark.asyncio
    async def test_get_summary_by_vendor_id(self, test_session):
        """Test getting order summary for vendor."""
        repo = OrderRepository(test_session)
        vendor_id = "SUMMARY-TEST-VENDOR"
        
        # Create test orders
        orders = [
            Order(
                order_id="SUM-1",
                vendor_id=vendor_id,
                items=[
                    {"name": "Item1", "quantity": 2, "price": 10.0},
                    {"name": "Item2", "quantity": 1, "price": 20.0}
                ],
                priority=True,
                address_line1="Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            ),
            Order(
                order_id="SUM-2",
                vendor_id=vendor_id,
                items=[{"name": "Item3", "quantity": 3, "price": 15.0}],
                priority=False,
                address_line1="Test Ave",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
        ]
        
        for order in orders:
            test_session.add(order)
        await test_session.flush()
        
        # Get summary
        summary = await repo.get_summary_by_vendor_id(vendor_id)
        
        assert summary["total_orders"] == 2
        assert summary["total_items"] == 3
        assert summary["total_priority_orders"] == 1
    
    @pytest.mark.asyncio
    async def test_update_status(self, test_session, create_test_order):
        """Test updating order status."""
        repo = OrderRepository(test_session)
        
        processed_at = datetime.now(timezone.utc)
        updated_order = await repo.update_status(
            create_test_order.order_id,
            create_test_order.vendor_id,
            "processed",
            processed_at
        )
        
        assert updated_order.status == "processed"
        assert updated_order.processed_at is not None
    
    @pytest.mark.asyncio
    async def test_update_status_not_found(self, test_session):
        """Test updating status of non-existent order."""
        repo = OrderRepository(test_session)
        
        with pytest.raises(NotFoundException):
            await repo.update_status(
                "NON-EXISTENT",
                "VENDOR-X",
                "processed"
            )
    
    @pytest.mark.asyncio
    async def test_exists(self, test_session, create_test_order):
        """Test checking if order exists."""
        repo = OrderRepository(test_session)
        
        # Existing order
        exists = await repo.exists(
            create_test_order.order_id,
            create_test_order.vendor_id
        )
        assert exists is True
        
        # Non-existent order
        exists = await repo.exists("NON-EXISTENT", "VENDOR-X")
        assert exists is False
