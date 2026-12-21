"""
Main FastAPI application entry point for the Corporate Event Management API.

Defines all RESTful API endpoints for authentication, event management (CRUD),
search/pagination, and employee event registrations with full OpenAPI documentation.
"""

from contextlib import asynccontextmanager
from datetime import date
from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

import services
from auth import create_access_token, get_current_user
from db import Base, engine, get_db
from models import User
from schemas import (
    EventCreate,
    EventResponse,
    EventUpdate,
    RegistrationCreate,
    RegistrationResponse,
    Token,
    UserCreate,
    UserResponse,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create database tables automatically on application startup."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield


app = FastAPI(
    title="Acme Corp - Corporate Event Management API",
    description=(
        "Backend API for managing corporate events, technical workshops, "
        "product launches, and employee registrations with JWT authentication."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


# ==========================================
# AUTHENTICATION ENDPOINTS (JWT)
# ==========================================

@app.post(
    "/auth/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Authentication"],
    summary="Register a new user account",
)
async def signup(user_data: UserCreate, db: AsyncSession = Depends(get_db)):
    """Create a new employee account to obtain credentials for protected endpoints."""
    return await services.register_user(db, user_data)


@app.post(
    "/auth/login",
    response_model=Token,
    status_code=status.HTTP_200_OK,
    tags=["Authentication"],
    summary="Authenticate user and get JWT access token",
)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """Verify username and password and return a Bearer JWT access token."""
    user = await services.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(data={"sub": user.username})
    return {"access_token": access_token, "token_type": "bearer"}


# ==========================================
# EVENT MANAGEMENT ENDPOINTS (CRUD + SEARCH + PAGINATION)
# ==========================================

@app.post(
    "/events",
    response_model=EventResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Events"],
    summary="Create a new corporate event (Protected)",
)
async def create_event(
    event_data: EventCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new event. Requires a valid JWT authentication token."""
    return await services.create_event(db, event_data)


@app.get(
    "/events",
    response_model=List[EventResponse],
    status_code=status.HTTP_200_OK,
    tags=["Events"],
    summary="Retrieve all events with pagination and filtering (Public)",
)
async def list_events(
    skip: int = Query(0, ge=0, description="Number of records to skip for pagination"),
    limit: int = Query(10, ge=1, le=100, description="Maximum number of events to return"),
    title: Optional[str] = Query(None, description="Filter events by title (partial match)"),
    date: Optional[date] = Query(None, description="Filter events by date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
):
    """Retrieve available corporate events. Supports pagination and filtering by title/date."""
    return await services.get_events(
        db=db, skip=skip, limit=limit, title=title, event_date=date
    )


@app.get(
    "/events/{id}",
    response_model=EventResponse,
    status_code=status.HTTP_200_OK,
    tags=["Events"],
    summary="Retrieve a specific event by ID (Public)",
)
async def get_event(id: int, db: AsyncSession = Depends(get_db)):
    """Retrieve full details of a single corporate event by its ID."""
    return await services.get_event_by_id(db, id)


@app.put(
    "/events/{id}",
    response_model=EventResponse,
    status_code=status.HTTP_200_OK,
    tags=["Events"],
    summary="Update an existing event (Protected)",
)
async def update_event(
    id: int,
    event_data: EventUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an existing event's details. Requires JWT authentication."""
    return await services.update_event(db, id, event_data)


@app.delete(
    "/events/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Events"],
    summary="Delete an event (Protected)",
)
async def delete_event(
    id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete an event by ID. Requires JWT authentication."""
    await services.delete_event(db, id)
    return None


# ==========================================
# EVENT REGISTRATION ENDPOINTS
# ==========================================

@app.post(
    "/events/{id}/registrations",
    response_model=RegistrationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Registrations"],
    summary="Register an employee for an event",
)
async def register_attendee(
    id: int,
    registration_data: RegistrationCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Register an employee for an event.
    Enforces event existence (404), duplicate prevention (409), and capacity limits (409).
    """
    return await services.register_for_event(db, id, registration_data)


@app.get(
    "/events/{id}/registrations",
    response_model=List[RegistrationResponse],
    status_code=status.HTTP_200_OK,
    tags=["Registrations"],
    summary="View all registrations for a specific event",
)
async def view_event_registrations(id: int, db: AsyncSession = Depends(get_db)):
    """Retrieve a list of all employees registered for the specified event."""
    return await services.get_event_registrations(db, id)


@app.delete(
    "/registrations/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Registrations"],
    summary="Cancel an event registration",
)
async def cancel_event_registration(id: int, db: AsyncSession = Depends(get_db)):
    """Cancel an existing registration by its registration ID."""
    await services.cancel_registration(db, id)
    return None