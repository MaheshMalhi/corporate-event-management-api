"""
Automated integration and unit tests for the Corporate Event Management API.

Uses pytest, httpx.AsyncClient, and an isolated in-memory SQLite async database
to verify authentication, event CRUD, validation, and registration business rules.
"""

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from db import Base, get_db
from main import app

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine, class_=AsyncSession, expire_on_commit=False
)


async def override_get_db():
    """Provide an isolated database session for each test."""
    async with TestSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    """Create tables before each test and drop them afterward."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client():
    """Provide an asynchronous HTTP client bound to the FastAPI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def get_auth_headers(client: AsyncClient) -> dict:
    """Helper to register a user, log in, and return Bearer auth headers."""
    await client.post(
        "/auth/signup",
        json={
            "username": "testadmin",
            "email": "admin@acmecorp.com",
            "password": "password123",
        },
    )
    login_res = await client.post(
        "/auth/login",
        data={"username": "testadmin", "password": "password123"},
    )
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_event_crud_and_auth(client: AsyncClient):
    """Verify unauthorized rejection (401) and authenticated event CRUD lifecycle."""
    event_payload = {
        "title": "Annual Tech Summit",
        "description": "Company-wide engineering conference",
        "event_date": "2026-12-30T09:00:00",
        "location": "Grand Hall",
        "max_capacity": 100,
    }

    # Creating event without JWT token must fail with 401
    unauth_res = await client.post("/events", json=event_payload)
    assert unauth_res.status_code == 401

    # Authenticate and create event (201)
    headers = await get_auth_headers(client)
    create_res = await client.post("/events", json=event_payload, headers=headers)
    assert create_res.status_code == 201
    event_id = create_res.json()["id"]

    # Retrieve event list (200)
    list_res = await client.get("/events?title=Summit")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # Update event (200)
    update_res = await client.put(
        f"/events/{event_id}", json={"location": "Main Auditorium"}, headers=headers
    )
    assert update_res.status_code == 200
    assert update_res.json()["location"] == "Main Auditorium"

    # Delete event (204) and confirm 404 afterward
    del_res = await client.delete(f"/events/{event_id}", headers=headers)
    assert del_res.status_code == 204
    get_deleted = await client.get(f"/events/{event_id}")
    assert get_deleted.status_code == 404


@pytest.mark.asyncio
async def test_registration_business_rules(client: AsyncClient):
    """Verify duplicate prevention (409), capacity limits (409), and 404 handling."""
    headers = await get_auth_headers(client)

    # Create an event with max_capacity = 1
    ev_res = await client.post(
        "/events",
        json={
            "title": "VIP Security Briefing",
            "event_date": "2026-12-29T14:00:00",
            "location": "Room 101",
            "max_capacity": 1,
        },
        headers=headers,
    )
    event_id = ev_res.json()["id"]

    # 1. Registering for non-existent event -> 404
    res_404 = await client.post(
        "/events/999/registrations",
        json={"employee_name": "John Doe", "employee_email": "john@acmecorp.com"},
    )
    assert res_404.status_code == 404

    # 2. First valid registration -> 201
    res_ok = await client.post(
        f"/events/{event_id}/registrations",
        json={"employee_name": "Sara Khan", "employee_email": "sara@acmecorp.com"},
    )
    assert res_ok.status_code == 201
    reg_id = res_ok.json()["id"]

    # 3. Duplicate registration by same email -> 409 Conflict
    res_dup = await client.post(
        f"/events/{event_id}/registrations",
        json={"employee_name": "Sara Khan", "employee_email": "sara@acmecorp.com"},
    )
    assert res_dup.status_code == 409

    # 4. Another employee when capacity (1) is full -> 409 Conflict
    res_full = await client.post(
        f"/events/{event_id}/registrations",
        json={"employee_name": "Bilal Ahmed", "employee_email": "bilal@acmecorp.com"},
    )
    assert res_full.status_code == 409

    # 5. Cancel registration -> 204
    cancel_res = await client.delete(f"/registrations/{reg_id}")
    assert cancel_res.status_code == 204