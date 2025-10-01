import asyncio
import pytest
from typing import AsyncGenerator, Generator

from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from src.core.database import Base, get_async_session
from src.main import app
from src.orders.models import Order


TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session", autouse=True)
def event_loop_policy():
    asyncio.set_event_loop_policy(None)


@pytest.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
        future=True
    )
    
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    yield engine
    
    await engine.dispose()


@pytest.fixture
async def test_session(test_engine) -> AsyncSession:
    async_session_maker = sessionmaker(
        test_engine,
        class_=AsyncSession,
        expire_on_commit=False
    )
    
    async with async_session_maker() as session:
        yield session
        await session.rollback()


@pytest.fixture
async def test_app(test_session) -> FastAPI:
    async def get_test_session():
        yield test_session
    
    app.dependency_overrides[get_async_session] = get_test_session
    
    yield app
    
    app.dependency_overrides.clear()


@pytest.fixture
async def test_client(test_app) -> AsyncClient:
    async with AsyncClient(
        app=test_app,
        base_url="http://test",
        headers={"Content-Type": "application/json"}
    ) as client:
        yield client


@pytest.fixture
def sample_order_data():
    return {
        "order_id": "TEST-ORDER-001",
        "vendor_id": "TEST-VENDOR-001",
        "items": [
            {"name": "Test Item 1", "quantity": 2, "price": 19.99},
            {"name": "Test Item 2", "quantity": 1, "price": 49.99}
        ],
        "priority": True,
        "address_line1": "123 Test Street",
        "address_line2": "Suite 100",
        "city": "Test City",
        "state": "TC",
        "postal_code": "12345",
        "country": "Test Country"
    }


@pytest.fixture
async def create_test_order(test_session, sample_order_data):
    order = Order(
        order_id=sample_order_data["order_id"],
        vendor_id=sample_order_data["vendor_id"],
        items=sample_order_data["items"],
        priority=sample_order_data["priority"],
        address_line1=sample_order_data["address_line1"],
        address_line2=sample_order_data["address_line2"],
        city=sample_order_data["city"],
        state=sample_order_data["state"],
        postal_code=sample_order_data["postal_code"],
        country=sample_order_data["country"],
        status="pending"
    )
    test_session.add(order)
    await test_session.flush()
    await test_session.refresh(order)
    return order