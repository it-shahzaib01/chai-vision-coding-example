import pytest
from datetime import datetime, timedelta, timezone
from fastapi import status


class TestCreateOrder:
    @pytest.mark.asyncio
    async def test_create_order_success(self, test_client, sample_order_data):
        response = await test_client.post(
            "/api/v1/orders/",
            json=sample_order_data
        )
        
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        
        assert data["order_id"] == sample_order_data["order_id"]
        assert data["vendor_id"] == sample_order_data["vendor_id"]
        assert data["status"] == "pending"
        assert len(data["items"]) == 2
        assert data["priority"] is True
    
    @pytest.mark.asyncio
    async def test_create_duplicate_order(self, test_client, sample_order_data):
        # first order
        response1 = await test_client.post(
            "/api/v1/orders/",
            json=sample_order_data
        )
        assert response1.status_code == status.HTTP_201_CREATED
        
        # duplicate should fail
        response2 = await test_client.post(
            "/api/v1/orders/",
            json=sample_order_data
        )
        assert response2.status_code == status.HTTP_409_CONFLICT
        assert "already exists" in response2.json()["detail"]
    
    @pytest.mark.asyncio
    async def test_create_order_invalid_data(self, test_client):
        invalid_data = {
            "order_id": "",
            "vendor_id": "TEST-VENDOR",
            "items": [],
            "address_line1": "",
            "city": "Test City",
            "state": "TC",
            "postal_code": "123",
            "country": "Test Country"
        }
        
        response = await test_client.post(
            "/api/v1/orders/",
            json=invalid_data
        )
        
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        errors = response.json()["errors"]
        assert any(e["field"] == "order_id" for e in errors)
        assert any(e["field"] == "items" for e in errors)
        assert any(e["field"] == "address_line1" for e in errors)
        assert any(e["field"] == "postal_code" for e in errors)
    
    @pytest.mark.asyncio
    async def test_create_order_rate_limit(self, test_client, sample_order_data):
        vendor_id = "RATE-LIMIT-TEST"
        
        # create 5 orders
        for i in range(5):
            order_data = {**sample_order_data}
            order_data["order_id"] = f"RATE-TEST-{i}"
            order_data["vendor_id"] = vendor_id
            
            response = await test_client.post(
                "/api/v1/orders/",
                json=order_data
            )
            assert response.status_code == status.HTTP_201_CREATED
        
        # 6th should fail
        order_data = {**sample_order_data}
        order_data["order_id"] = "RATE-TEST-6"
        order_data["vendor_id"] = vendor_id
        
        response = await test_client.post(
            "/api/v1/orders/",
            json=order_data
        )
        assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert "Rate limit exceeded" in response.json()["detail"]


class TestGetVendorOrders:
    @pytest.mark.asyncio
    async def test_get_vendor_orders_success(self, test_client, test_session):
        vendor_id = "TEST-VENDOR-002"
        
        # setup test data
        from src.orders.models import Order
        
        orders_data = [
            {"order_id": "ORD-1", "priority": False, "created_at": datetime.now(timezone.utc) - timedelta(hours=3)},
            {"order_id": "ORD-2", "priority": True, "created_at": datetime.now(timezone.utc) - timedelta(hours=2)},
            {"order_id": "ORD-3", "priority": False, "created_at": datetime.now(timezone.utc) - timedelta(hours=1)},
            {"order_id": "ORD-4", "priority": True, "created_at": datetime.now(timezone.utc)},
        ]
        
        for order_data in orders_data:
            order = Order(
                order_id=order_data["order_id"],
                vendor_id=vendor_id,
                items=[{"name": "Test", "quantity": 1, "price": 10.0}],
                priority=order_data["priority"],
                address_line1="123 Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country",
                status="pending"
            )
            order.created_at = order_data["created_at"]
            test_session.add(order)
        
        await test_session.commit()
        
        response = await test_client.get(f"/api/v1/orders/{vendor_id}")
        assert response.status_code == status.HTTP_200_OK
        
        orders = response.json()
        assert len(orders) == 4
        
        # check sort order
        assert orders[0]["order_id"] == "ORD-4"
        assert orders[1]["order_id"] == "ORD-2"
        assert orders[2]["order_id"] == "ORD-3"
        assert orders[3]["order_id"] == "ORD-1"
    
    @pytest.mark.asyncio
    async def test_get_vendor_orders_with_filters(self, test_client, create_test_order):
        vendor_id = create_test_order.vendor_id
        
        start_date = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        response = await test_client.get(
            f"/api/v1/orders/{vendor_id}",
            params={"start_date": start_date, "priority": True}
        )
        
        assert response.status_code == status.HTTP_200_OK
        orders = response.json()
        assert len(orders) == 1
        assert orders[0]["priority"] is True
    
    @pytest.mark.asyncio
    async def test_get_vendor_orders_pagination(self, test_client, test_session):
        vendor_id = "PAGINATION-TEST"
        
        # create test data
        from src.orders.models import Order
        
        for i in range(15):
            order = Order(
                order_id=f"PAGE-{i}",
                vendor_id=vendor_id,
                items=[{"name": "Test", "quantity": 1, "price": 10.0}],
                address_line1="123 Test St",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
            test_session.add(order)
        
        await test_session.flush()
        
        response = await test_client.get(
            f"/api/v1/orders/{vendor_id}",
            params={"limit": 5, "offset": 0}
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.json()) == 5
        
        response = await test_client.get(
            f"/api/v1/orders/{vendor_id}",
            params={"limit": 5, "offset": 10}
        )
        assert response.status_code == status.HTTP_200_OK
        assert len(response.json()) == 5


class TestGetVendorSummary:
    @pytest.mark.asyncio
    async def test_get_vendor_summary(self, test_client, test_session):
        vendor_id = "SUMMARY-TEST"
        
        from src.orders.models import Order
        
        orders = [
            Order(
                order_id="SUM-1",
                vendor_id=vendor_id,
                items=[
                    {"name": "Item1", "quantity": 2, "price": 10.0},
                    {"name": "Item2", "quantity": 1, "price": 20.0}
                ],
                priority=True,
                address_line1="123 Test St",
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
                address_line1="456 Test Ave",
                city="Test City",
                state="TC",
                postal_code="12345",
                country="Test Country"
            )
        ]
        
        for order in orders:
            test_session.add(order)
        await test_session.flush()
        
        response = await test_client.get(f"/api/v1/orders/summary/{vendor_id}")
        assert response.status_code == status.HTTP_200_OK
        
        summary = response.json()
        assert summary["total_orders"] == 2
        assert summary["total_items"] == 3
        assert summary["total_priority_orders"] == 1


class TestGetOrderStatus:
    @pytest.mark.asyncio
    async def test_get_order_status_success(self, test_client, create_test_order):
        response = await test_client.get(
            f"/api/v1/orders/status/{create_test_order.order_id}"
        )
        
        assert response.status_code == status.HTTP_200_OK
        assert response.json()["status"] == "pending"
    
    @pytest.mark.asyncio
    async def test_get_order_status_not_found(self, test_client):
        response = await test_client.get(
            "/api/v1/orders/status/NON-EXISTENT-ORDER"
        )
        
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert "not found" in response.json()["detail"]