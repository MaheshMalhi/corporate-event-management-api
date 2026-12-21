# corporate-event-management-api
# Acme Corp — Corporate Event Management API

A production-ready, asynchronous RESTful backend and interactive web dashboard built with **FastAPI**, **PostgreSQL**, and **SQLAlchemy 2.0** for managing corporate events, technical workshops, and employee registrations.

## Key Features
- **Full Event CRUD:** Create, read, update, and delete corporate events with strict Pydantic validation.
- **Employee Registration System:** Enforces business rules including event existence (`404`), duplicate registration prevention (`409 Conflict`), and maximum attendee capacity limits (`409 Conflict`).
- **JWT Authentication & Authorization:** OAuth2 password flow with `bcrypt` password hashing protecting write operations (`POST`, `PUT`, `DELETE` on `/events`).
- **Search & Pagination:** Filter events by partial `title` match or calendar `date`, with `skip` and `limit` pagination.
- **Interactive Web Dashboard & Swagger UI:** Built-in web portal at `/` alongside enhanced OpenAPI documentation at `/docs`.

## Tech Stack
- **Framework:** FastAPI (Python 3.11+)
- **Database & ORM:** PostgreSQL with SQLAlchemy 2.0 (`asyncpg` driver)
- **Validation & Security:** Pydantic v2, `python-jose` (JWT), `passlib[bcrypt]`
- **Testing:** `pytest`, `pytest-asyncio`, `httpx`

## Setup & Installation

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/MaheshMalhi/corporate-event-management-api.git](https://github.com/MaheshMalhi/corporate-event-management-api.git)
   cd corporate-event-management-api