"""
Database configuration and asynchronous session management module.

This module sets up the SQLAlchemy 2.0 async engine, session factory,
and declarative base for the Corporate Event Management API.
"""

import os
from typing import AsyncGenerator
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

# Load environment variables from .env file
load_dotenv()

# Retrieve database URL from environment variables
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:admin123@localhost:5432/acme_events_db",
)

# Create the SQLAlchemy 2.0 Asynchronous Engine
engine = create_async_engine(DATABASE_URL, echo=False)

# Create an async session factory for database operations
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""
    pass


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency generator that yields an asynchronous database session.

    Ensures the session is properly closed after the request completes.
    """
    async with AsyncSessionLocal() as session:
        yield session