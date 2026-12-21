"""
Pydantic schemas for request validation and response serialization.

Defines strict validation rules for Users, Authentication tokens,
Corporate Events, and Event Registrations.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ==========================================
# USER & AUTHENTICATION SCHEMAS
# ==========================================

class UserCreate(BaseModel):
    """Schema for registering a new employee/user account."""

    username: str = Field(..., min_length=3, max_length=50, description="Unique username")
    email: EmailStr = Field(..., description="Valid corporate email address")
    password: str = Field(..., min_length=6, description="Password (minimum 6 characters)")


class UserResponse(BaseModel):
    """Schema for returning user details without exposing the password."""

    id: int
    username: str
    email: EmailStr

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    """Schema for JWT access token response."""

    access_token: str
    token_type: str


# ==========================================
# EVENT SCHEMAS
# ==========================================

class EventBase(BaseModel):
    """Shared properties and validation rules for Corporate Events."""

    title: str = Field(..., min_length=1, max_length=150, description="Event title cannot be empty")
    description: Optional[str] = Field(None, description="Detailed description of the event")
    event_date: datetime = Field(..., description="Date and time of the event (ISO format)")
    location: str = Field(..., min_length=1, max_length=150, description="Event venue or online link")
    max_capacity: int = Field(..., gt=0, description="Maximum attendee capacity (must be greater than 0)")

    @field_validator("title", "location")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        """Ensure string fields are not just whitespace."""
        if not value or not value.strip():
            raise ValueError("Field cannot be empty or contain only whitespace.")
        return value.strip()


class EventCreate(EventBase):
    """Schema for creating a new event."""
    pass


class EventUpdate(BaseModel):
    """Schema for updating an existing event (all fields optional for flexibility)."""

    title: Optional[str] = Field(None, min_length=1, max_length=150)
    description: Optional[str] = None
    event_date: Optional[datetime] = None
    location: Optional[str] = Field(None, min_length=1, max_length=150)
    max_capacity: Optional[int] = Field(None, gt=0)

    @field_validator("title", "location")
    @classmethod
    def must_not_be_blank_if_provided(cls, value: Optional[str]) -> Optional[str]:
        """Ensure provided string fields are not just whitespace."""
        if value is not None and not value.strip():
            raise ValueError("Field cannot be empty or contain only whitespace.")
        return value.strip() if value else value


class EventResponse(EventBase):
    """Schema for returning event details in API responses."""

    id: int

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# REGISTRATION SCHEMAS
# ==========================================

class RegistrationCreate(BaseModel):
    """Schema for registering an employee for an event."""

    employee_name: str = Field(..., min_length=2, max_length=100, description="Full name of the employee")
    employee_email: EmailStr = Field(..., description="Official email address of the employee")

    @field_validator("employee_name")
    @classmethod
    def name_must_not_be_blank(cls, value: str) -> str:
        """Ensure employee name is not just whitespace."""
        if not value or not value.strip():
            raise ValueError("Employee name cannot be empty.")
        return value.strip()


class RegistrationResponse(BaseModel):
    """Schema for returning registration confirmation details."""

    id: int
    event_id: int
    employee_name: str
    employee_email: EmailStr
    registered_at: datetime

    model_config = ConfigDict(from_attributes=True)