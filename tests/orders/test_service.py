"""
Tests for order service layer.
"""
import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.orders.service import OrderService
from src.orders.schemas import OrderCreateSchema, OrderItemSchema
from src.core.exceptions import NotFoundException


class TestOrderService:
    """Test cases for OrderService."""
    
    @pytest.mark.asyncio
    async def test_create_order_success(self, test_session, sample_order_data):
        """Test successful order creation."""
        service = OrderService(test_session)
        
        # Create order schema
        order_schema = OrderCreateSchema(**sample_order_data)
        
        # Mock background tasks
        background_tasks = Mock()
        background_tasks.add_task = Mock()
        
        # Create order
        result = await service.create_order(order_schema, background_tasks)
        
        assert result.order_id == sample_order_data["order_id"]
        assert result.vendor_id == sample_order_data["vendor_id"]
        assert result.status == "pending"
        assert len(result.items) == 2
        
        # Check background task was added
        background_tasks.add_task.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_create_order_without_background_tasks(self, test_session, sample_order_data):
        """Test order creation without background tasks (manual queueing)."""
        service = OrderService(test_session)
        
        # Create order schema
        order_schema = OrderCreateSchema(**sample_order_data)
        
        # Mock the queue
        with patch('src.orders.service.OrderService._queue_for_processing') as mock_queue:
            mock_queue.return_value = None
            
            # Create order without background tasks
            result = await service.create_order(order_schema)
            
            assert result.order_id == sample_order_data["order_id"]
            mock_queue.assert_called_once_with(
                sample_order_data["order_id"],
                sample_order_data["vendor_id"]
            )
    
    @pytest.mark.asyncio
    async def test_get_vendor_orders(self, test_session):
        """Test getting vendor orders."""
        service = OrderService(test_session)
        vendor_id = "SERVICE-TEST-VENDOR"
        
        # Create test orders
        from src.orders.models import Order
        
        for i in range(3):
            order = Order(
                order_id=f"SERVICE-ORD-{i}",
                vendor_id=vendor_id,
                items=[{"name": f"Item {i}", "quantity": 1, "price": 10.0}],
                priority=i % 2 == 0,  # Alternate priority
                address_line1="Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
            test_session.add(order)
        
        await test_session.flush()
        
        # Get orders
        orders = await service.get_vendor_orders(vendor_id, limit=10)
        
        assert len(orders) == 3
        assert all(o.vendor_id == vendor_id for o in orders)
        # Check priority orders come first
        priority_orders = [o for o in orders if o.priority]
        non_priority_orders = [o for o in orders if not o.priority]
        assert orders[:len(priority_orders)] == priority_orders
    
    @pytest.mark.asyncio
    async def test_get_vendor_summary(self, test_session):
        """Test getting vendor summary."""
        service = OrderService(test_session)
        vendor_id = "SUMMARY-SERVICE-VENDOR"
        
        # Create test orders
        from src.orders.models import Order
        
        orders = [
            Order(
                order_id="SVC-SUM-1",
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
                order_id="SVC-SUM-2",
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
        summary = await service.get_vendor_summary(vendor_id)
        
        assert summary.total_orders == 2
        assert summary.total_items == 3
        assert summary.total_priority_orders == 1
    
    @pytest.mark.asyncio
    async def test_get_order_status_success(self, test_session, create_test_order):
        """Test getting order status."""
        service = OrderService(test_session)
        
        status = await service.get_order_status(create_test_order.order_id)
        
        assert status.status == "pending"
    
    @pytest.mark.asyncio
    async def test_get_order_status_not_found(self, test_session):
        """Test getting status of non-existent order."""
        service = OrderService(test_session)
        
        with pytest.raises(NotFoundException) as exc_info:
            await service.get_order_status("NON-EXISTENT-ORDER")
        
        assert "not found" in str(exc_info.value)
    
    @pytest.mark.asyncio
    async def test_process_order(self, test_session, create_test_order):
        """Test processing an order."""
        service = OrderService(test_session)
        
        # Acquire processing lock
        await service.repository.try_acquire_processing_lock(
            create_test_order.order_id,
            create_test_order.vendor_id
        )

        # Process the order
        await service.process_order(
            create_test_order.order_id,
            create_test_order.vendor_id
        )
        
        # Check order was updated
        from src.orders.models import Order
        from sqlalchemy import select
        
        stmt = select(Order).where(Order.order_id == create_test_order.order_id)
        result = await test_session.execute(stmt)
        updated_order = result.scalar_one()
        
        assert updated_order.status == "processed"
        assert updated_order.processed_at is not None
    
    @pytest.mark.asyncio
    async def test_queue_for_processing(self, test_session):
        """Test queueing order for processing."""
        service = OrderService(test_session)
        
        # Mock the order queue
        with patch('src.orders.tasks.order_queue') as mock_queue:
            mock_queue.put = AsyncMock()
            
            await service._queue_for_processing("TEST-123", "VENDOR-123")
            
            mock_queue.put.assert_called_once_with({
                'order_id': 'TEST-123',
                'vendor_id': 'VENDOR-123'
            })
