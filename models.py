"""
SQLAlchemy ORM database models for the Corporate Event Management System.

Defines the database tables for Users, Events, and Event Registrations
along with their relationships and constraints.
"""

from datetime import datetime
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship
from db import Base


class User(Base):
    """Represents an authenticated employee/user who can manage events."""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)


class Event(Base):
    """Represents a corporate event organized by Acme Corp."""

    __tablename__ = "events"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), index=True, nullable=False)
    description = Column(Text, nullable=True)
    event_date = Column(DateTime, nullable=False)
    location = Column(String(150), nullable=False)
    max_capacity = Column(Integer, nullable=False)

    # Relationship: One event can have multiple registrations; deleting an event deletes its registrations
    registrations = relationship(
        "Registration", back_populates="event", cascade="all, delete-orphan"
    )


class Registration(Base):
    """Represents an employee's registration for a specific corporate event."""

    __tablename__ = "registrations"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(Integer, ForeignKey("events.id", ondelete="CASCADE"), nullable=False)
    employee_name = Column(String(100), nullable=False)
    employee_email = Column(String(100), nullable=False)
    registered_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationship back to the Event model
    event = relationship("Event", back_populates="registrations")

    # Database-level rule: Prevent the same employee email from registering twice for the same event
    __table_args__ = (
        UniqueConstraint("event_id", "employee_email", name="uq_event_employee_email"),
    )