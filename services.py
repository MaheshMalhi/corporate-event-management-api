"""
Service layer containing business logic and asynchronous database operations.

Separates database queries, business rule enforcement, and error handling
from the FastAPI route handlers.
"""

from datetime import date, datetime, time
from typing import List, Optional
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import hash_password, verify_password
from models import Event, Registration, User
from schemas import EventCreate, EventUpdate, RegistrationCreate, UserCreate


# ==========================================
# USER AUTHENTICATION SERVICES
# ==========================================

async def register_user(db: AsyncSession, user_data: UserCreate) -> User:
    """
    Create a new user account with a hashed password.

    Raises HTTP 409 Conflict if the username or email is already registered.
    """
    existing_user_query = select(User).where(
        (User.username == user_data.username) | (User.email == user_data.email)
    )
    result = await db.execute(existing_user_query)
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username or email is already registered.",
        )

    new_user = User(
        username=user_data.username,
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user


async def authenticate_user(db: AsyncSession, username: str, password: str) -> Optional[User]:
    """Verify username and password; return the User object if valid, else None."""
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        return None
    return user


# ==========================================
# EVENT MANAGEMENT SERVICES (CRUD + SEARCH + PAGINATION)
# ==========================================

async def create_event(db: AsyncSession, event_data: EventCreate) -> Event:
    """Create and persist a new corporate event in the database."""
    # Strip timezone info if present to ensure consistent naive UTC storage in PostgreSQL
    clean_date = (
        event_data.event_date.replace(tzinfo=None)
        if event_data.event_date.tzinfo
        else event_data.event_date
    )
    new_event = Event(
        title=event_data.title,
        description=event_data.description,
        event_date=clean_date,
        location=event_data.location,
        max_capacity=event_data.max_capacity,
    )
    db.add(new_event)
    await db.commit()
    await db.refresh(new_event)
    return new_event


async def get_events(
    db: AsyncSession,
    skip: int = 0,
    limit: int = 10,
    title: Optional[str] = None,
    event_date: Optional[date] = None,
) -> List[Event]:
    """
    Retrieve a paginated list of events with optional filtering by title and date.
    """
    query = select(Event)

    # Filter by title (case-insensitive partial match)
    if title:
        query = query.where(Event.title.ilike(f"%{title.strip()}%"))

    # Filter by specific calendar date (matches full day from 00:00:00 to 23:59:59)
    if event_date:
        start_of_day = datetime.combine(event_date, time.min)
        end_of_day = datetime.combine(event_date, time.max)
        query = query.where(Event.event_date >= start_of_day, Event.event_date <= end_of_day)

    # Apply ordering and pagination
    query = query.order_by(Event.id.asc()).offset(skip).limit(limit)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_event_by_id(db: AsyncSession, event_id: int) -> Event:
    """
    Retrieve a single event by its ID.

    Raises HTTP 404 Not Found if the event does not exist.
    """
    result = await db.execute(select(Event).where(Event.id == event_id))
    event = result.scalar_one_or_none()
    if not event:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Event with ID {event_id} not found.",
        )
    return event


async def update_event(db: AsyncSession, event_id: int, event_data: EventUpdate) -> Event:
    """
    Update an existing event's details.

    Raises HTTP 404 Not Found if the event does not exist.
    """
    event = await get_event_by_id(db, event_id)
    update_fields = event_data.model_dump(exclude_unset=True)

    for key, value in update_fields.items():
        if key == "event_date" and value is not None and value.tzinfo:
            value = value.replace(tzinfo=None)
        setattr(event, key, value)

    await db.commit()
    await db.refresh(event)
    return event


async def delete_event(db: AsyncSession, event_id: int) -> None:
    """
    Delete an existing event by ID.

    Raises HTTP 404 Not Found if the event does not exist.
    """
    event = await get_event_by_id(db, event_id)
    await db.delete(event)
    await db.commit()


# ==========================================
# EVENT REGISTRATION SERVICES & BUSINESS RULES
# ==========================================

async def register_for_event(
    db: AsyncSession, event_id: int, reg_data: RegistrationCreate
) -> Registration:
    """
    Register an employee for a specific event while enforcing all business rules:
    1. Event must exist (404 Not Found).
    2. Employee cannot register for the same event twice (409 Conflict).
    3. Event cannot exceed its maximum capacity (409 Conflict).
    """
    # Rule 1: Verify the event exists
    event = await get_event_by_id(db, event_id)

    # Rule 2: Prevent duplicate registration by the same employee email for this event
    duplicate_query = select(Registration).where(
        Registration.event_id == event_id,
        func.lower(Registration.employee_email) == reg_data.employee_email.lower(),
    )
    duplicate_result = await db.execute(duplicate_query)
    if duplicate_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Employee is already registered for this event.",
        )

    # Rule 3: Check current registration count against max_capacity
    count_query = select(func.count(Registration.id)).where(Registration.event_id == event_id)
    count_result = await db.execute(count_query)
    current_registrations = count_result.scalar() or 0

    if current_registrations >= event.max_capacity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Event has reached its maximum attendee capacity.",
        )

    # Create and save the registration
    new_registration = Registration(
        event_id=event_id,
        employee_name=reg_data.employee_name,
        employee_email=reg_data.employee_email,
    )
    db.add(new_registration)
    await db.commit()
    await db.refresh(new_registration)
    return new_registration


async def get_event_registrations(db: AsyncSession, event_id: int) -> List[Registration]:
    """
    Retrieve all registrations for a specific event.

    Raises HTTP 404 Not Found if the event does not exist.
    """
    # Ensure event exists first
    await get_event_by_id(db, event_id)

    result = await db.execute(
        select(Registration)
        .where(Registration.event_id == event_id)
        .order_by(Registration.id.asc())
    )
    return list(result.scalars().all())


async def cancel_registration(db: AsyncSession, registration_id: int) -> None:
    """
    Cancel (delete) an existing registration by its ID.

    Raises HTTP 404 Not Found if the registration does not exist.
    """
    result = await db.execute(select(Registration).where(Registration.id == registration_id))
    registration = result.scalar_one_or_none()
    if not registration:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Registration with ID {registration_id} not found.",
        )

    await db.delete(registration)
    await db.commit()