"""
Main FastAPI application entry point for the Corporate Event Management API.

Defines all RESTful API endpoints for authentication, event management (CRUD),
search/pagination, employee event registrations, and an interactive web dashboard.
"""

from contextlib import asynccontextmanager
from datetime import date
from typing import List, Optional
from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import HTMLResponse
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
    title="Acme Corp — Event Management Portal & API",
    description=(
        "Enterprise backend API for managing corporate events, technical workshops, "
        "product launches, and employee registrations with JWT authentication."
    ),
    version="1.0.0",
    lifespan=lifespan,
    swagger_ui_parameters={
        "persistAuthorization": True,
        "docExpansion": "list",
        "filter": True,
        "syntaxHighlight.theme": "monokai",
    },
)


# ==========================================
# MODERN INTERACTIVE WEB UI (ROOT DASHBOARD)
# ==========================================

@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def serve_dashboard():
    """Serve a modern, responsive web UI for managing Acme Corp events."""
    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Acme Corp | Event Management Portal</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
  <style>
    body { font-family: 'Inter', sans-serif; background: radial-gradient(circle at top left, #0f172a, #020617); }
    .glass { background: rgba(30, 41, 59, 0.65); backdrop-filter: blur(14px); border: 1px solid rgba(148, 163, 184, 0.15); }
  </style>
</head>
<body class="text-slate-100 min-h-screen">
  <!-- Navbar -->
  <nav class="border-b border-slate-800/80 bg-slate-950/70 backdrop-blur-md sticky top-0 z-50">
    <div class="max-w-6xl mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-500 to-cyan-400 flex items-center justify-center font-bold text-slate-950 text-lg shadow-lg shadow-indigo-500/30">
          A
        </div>
        <div>
          <h1 class="font-bold text-lg tracking-tight text-white">Acme Corp Events</h1>
          <p class="text-xs text-slate-400">Corporate Event & Registration Hub</p>
        </div>
      </div>
      <div class="flex items-center gap-3">
        <span id="authBadge" class="text-xs px-3 py-1.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
          Guest Mode (Read Only)
        </span>
        <button onclick="toggleAuthModal()" id="authBtn" class="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-sm font-medium transition shadow-md shadow-indigo-600/20">
          Organizer Login
        </button>
        <a href="/docs" target="_blank" class="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-sm font-medium text-cyan-300 border border-slate-700 transition">
          API Docs ↗
        </a>
      </div>
    </div>
  </nav>

  <!-- Main Container -->
  <main class="max-w-6xl mx-auto px-6 py-8 space-y-8">
    <!-- Toast Notification -->
    <div id="toast" class="hidden fixed bottom-6 right-6 z-50 px-5 py-3.5 rounded-xl shadow-2xl text-sm font-medium border transition-all"></div>

    <!-- Header & Search Bar -->
    <div class="glass rounded-2xl p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
      <div>
        <h2 class="text-2xl font-bold text-white">Upcoming Corporate Events</h2>
        <p class="text-sm text-slate-400 mt-1">Browse workshops, town halls, and register employees with live capacity tracking.</p>
      </div>
      <div class="flex flex-wrap items-center gap-3">
        <input id="searchTitle" type="text" placeholder="Search by title..." oninput="loadEvents()"
          class="px-4 py-2 rounded-xl bg-slate-900/90 border border-slate-700 text-sm focus:outline-none focus:border-indigo-500" />
        <input id="searchDate" type="date" onchange="loadEvents()"
          class="px-4 py-2 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-slate-300 focus:outline-none focus:border-indigo-500" />
        <button onclick="resetFilters()" class="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-xs text-slate-300">
          Reset
        </button>
      </div>
    </div>

    <!-- Create Event Panel (Visible when Logged In) -->
    <section id="createEventSection" class="hidden glass rounded-2xl p-6 border-indigo-500/30">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-lg font-semibold text-indigo-300">+ Create New Corporate Event</h3>
        <span class="text-xs text-slate-400">JWT Protected Action</span>
      </div>
      <form onsubmit="createEvent(event)" class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <input id="evTitle" required placeholder="Event Title (e.g., Q4 Engineering Summit)"
          class="px-4 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm focus:border-indigo-500 focus:outline-none" />
        <input id="evLocation" required placeholder="Location (e.g., Auditorium B / Zoom)"
          class="px-4 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm focus:border-indigo-500 focus:outline-none" />
        <input id="evDate" type="datetime-local" required
          class="px-4 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm text-slate-300 focus:border-indigo-500 focus:outline-none" />
        <input id="evCapacity" type="number" min="1" required placeholder="Max Capacity (e.g., 50)"
          class="px-4 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm focus:border-indigo-500 focus:outline-none" />
        <textarea id="evDesc" rows="2" placeholder="Event Description (optional)"
          class="md:col-span-2 px-4 py-2.5 rounded-xl bg-slate-900/90 border border-slate-700 text-sm focus:border-indigo-500 focus:outline-none"></textarea>
        <div class="md:col-span-2 flex justify-end">
          <button type="submit" class="px-6 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-500 hover:opacity-95 font-semibold text-sm text-white shadow-lg shadow-indigo-500/25">
            Publish Event
          </button>
        </div>
      </form>
    </section>

    <!-- Events Grid -->
    <div id="eventsGrid" class="grid grid-cols-1 md:grid-cols-2 gap-6"></div>
  </main>

  <!-- Auth Modal (Login / Signup) -->
  <div id="authModal" class="hidden fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
    <div class="glass rounded-2xl max-w-md w-full p-6 space-y-5 relative">
      <button onclick="toggleAuthModal()" class="absolute top-4 right-4 text-slate-400 hover:text-white">✕</button>
      <div class="flex gap-4 border-b border-slate-700 pb-3">
        <button id="tabLogin" onclick="switchAuthTab('login')" class="font-semibold text-indigo-400 border-b-2 border-indigo-400 pb-1">Login</button>
        <button id="tabSignup" onclick="switchAuthTab('signup')" class="font-semibold text-slate-400 pb-1">Create Account</button>
      </div>
      <form id="authForm" onsubmit="handleAuth(event)" class="space-y-4">
        <div>
          <label class="text-xs text-slate-400">Username</label>
          <input id="authUsername" required class="w-full mt-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm" />
        </div>
        <div id="emailField" class="hidden">
          <label class="text-xs text-slate-400">Corporate Email</label>
          <input id="authEmail" type="email" class="w-full mt-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm" />
        </div>
        <div>
          <label class="text-xs text-slate-400">Password</label>
          <input id="authPassword" type="password" required class="w-full mt-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm" />
        </div>
        <button type="submit" id="authSubmitBtn" class="w-full py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 font-semibold text-sm">
          Sign In
        </button>
      </form>
    </div>
  </div>

  <!-- Register Employee Modal -->
  <div id="regModal" class="hidden fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
    <div class="glass rounded-2xl max-w-md w-full p-6 space-y-4 relative">
      <button onclick="closeRegModal()" class="absolute top-4 right-4 text-slate-400 hover:text-white">✕</button>
      <h3 class="text-lg font-bold text-white">Register Employee</h3>
      <p id="regEventTitle" class="text-xs text-cyan-400"></p>
      <form onsubmit="submitRegistration(event)" class="space-y-4">
        <input type="hidden" id="regEventId" />
        <div>
          <label class="text-xs text-slate-400">Employee Full Name</label>
          <input id="regName" required placeholder="e.g., Ali Raza" class="w-full mt-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm" />
        </div>
        <div>
          <label class="text-xs text-slate-400">Corporate Email</label>
          <input id="regEmail" type="email" required placeholder="ali@acmecorp.com" class="w-full mt-1 px-4 py-2.5 rounded-xl bg-slate-900 border border-slate-700 text-sm" />
        </div>
        <button type="submit" class="w-full py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 font-semibold text-sm">
          Confirm Registration
        </button>
      </form>
    </div>
  </div>

  <script>
    let token = localStorage.getItem('acme_token') || '';
    let authMode = 'login';

    function showToast(msg, isError = false) {
      const t = document.getElementById('toast');
      t.textContent = msg;
      t.className = `fixed bottom-6 right-6 z-50 px-5 py-3.5 rounded-xl shadow-2xl text-sm font-medium border ${
        isError ? 'bg-rose-950/90 border-rose-500/50 text-rose-200' : 'bg-emerald-950/90 border-emerald-500/50 text-emerald-200'
      }`;
      t.classList.remove('hidden');
      setTimeout(() => t.classList.add('hidden'), 3500);
    }

    function updateAuthUI() {
      const badge = document.getElementById('authBadge');
      const btn = document.getElementById('authBtn');
      const createSec = document.getElementById('createEventSection');
      if (token) {
        badge.textContent = 'Authenticated Organizer';
        badge.className = 'text-xs px-3 py-1.5 rounded-full bg-emerald-950 text-emerald-300 border border-emerald-700';
        btn.textContent = 'Logout';
        btn.onclick = logout;
        createSec.classList.remove('hidden');
      } else {
        badge.textContent = 'Guest Mode (Read Only)';
        badge.className = 'text-xs px-3 py-1.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700';
        btn.textContent = 'Organizer Login';
        btn.onclick = toggleAuthModal;
        createSec.classList.add('hidden');
      }
    }

    function toggleAuthModal() {
      document.getElementById('authModal').classList.toggle('hidden');
    }

    function switchAuthTab(mode) {
      authMode = mode;
      document.getElementById('emailField').classList.toggle('hidden', mode === 'login');
      document.getElementById('authSubmitBtn').textContent = mode === 'login' ? 'Sign In' : 'Register Account';
      document.getElementById('tabLogin').className = mode === 'login'
        ? 'font-semibold text-indigo-400 border-b-2 border-indigo-400 pb-1' : 'font-semibold text-slate-400 pb-1';
      document.getElementById('tabSignup').className = mode === 'signup'
        ? 'font-semibold text-indigo-400 border-b-2 border-indigo-400 pb-1' : 'font-semibold text-slate-400 pb-1';
    }

    async function handleAuth(e) {
      e.preventDefault();
      const username = document.getElementById('authUsername').value;
      const password = document.getElementById('authPassword').value;
      if (authMode === 'signup') {
        const email = document.getElementById('authEmail').value;
        const res = await fetch('/auth/signup', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ username, email, password })
        });
        const data = await res.json();
        if (!res.ok) return showToast(data.detail || 'Signup failed', true);
        showToast('Account created! Now signing you in...');
      }
      const formData = new URLSearchParams();
      formData.append('username', username);
      formData.append('password', password);
      const res = await fetch('/auth/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: formData
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.detail || 'Login failed', true);
      token = data.access_token;
      localStorage.setItem('acme_token', token);
      toggleAuthModal();
      updateAuthUI();
      loadEvents();
      showToast('Welcome back, ' + username + '!');
    }

    function logout() {
      token = '';
      localStorage.removeItem('acme_token');
      updateAuthUI();
      loadEvents();
      showToast('Logged out successfully.');
    }

    async function loadEvents() {
      const title = document.getElementById('searchTitle').value;
      const dateVal = document.getElementById('searchDate').value;
      const params = new URLSearchParams();
      if (title) params.append('title', title);
      if (dateVal) params.append('date', dateVal);

      const res = await fetch('/events?' + params.toString());
      const events = await res.json();
      const grid = document.getElementById('eventsGrid');

      if (!events.length) {
        grid.innerHTML = `<div class="md:col-span-2 glass rounded-2xl p-10 text-center text-slate-400">No events found. Login as an organizer to create one!</div>`;
        return;
      }

      grid.innerHTML = '';
      for (const ev of events) {
        const regRes = await fetch(`/events/${ev.id}/registrations`);
        const regs = regRes.ok ? await regRes.json() : [];
        const pct = Math.min(100, Math.round((regs.length / ev.max_capacity) * 100));
        const isFull = regs.length >= ev.max_capacity;

        const card = document.createElement('div');
        card.className = 'glass rounded-2xl p-6 flex flex-col justify-between space-y-5 hover:border-indigo-500/40 transition';
        card.innerHTML = `
          <div class="space-y-2">
            <div class="flex items-start justify-between gap-2">
              <h3 class="text-lg font-bold text-white">${ev.title}</h3>
              <span class="text-xs px-2.5 py-1 rounded-full ${isFull ? 'bg-rose-500/20 text-rose-300' : 'bg-cyan-500/20 text-cyan-300'}">
                ${isFull ? 'Full' : 'Open'}
              </span>
            </div>
            <p class="text-sm text-slate-400">${ev.description || 'Corporate event at Acme Corp.'}</p>
            <div class="pt-2 space-y-1 text-xs text-slate-300">
              <div>📅 <strong>Date:</strong> ${new Date(ev.event_date).toLocaleString()}</div>
              <div>📍 <strong>Location:</strong> ${ev.location}</div>
            </div>
          </div>

          <div class="space-y-3">
            <div>
              <div class="flex justify-between text-xs mb-1">
                <span class="text-slate-400">Capacity</span>
                <span class="font-medium text-slate-200">${regs.length} / ${ev.max_capacity} seats</span>
              </div>
              <div class="w-full h-2 rounded-full bg-slate-800 overflow-hidden">
                <div class="h-full ${isFull ? 'bg-rose-500' : 'bg-gradient-to-r from-indigo-500 to-cyan-400'}" style="width: ${pct}%"></div>
              </div>
            </div>

            <div class="flex items-center gap-2 pt-1">
              <button onclick="openRegModal(${ev.id}, '${ev.title.replace(/'/g, "\\'")}')" ${isFull ? 'disabled' : ''}
                class="flex-1 py-2 rounded-xl text-xs font-semibold transition ${
                  isFull ? 'bg-slate-800 text-slate-500 cursor-not-allowed' : 'bg-indigo-600 hover:bg-indigo-500 text-white'
                }">
                ${isFull ? 'Capacity Reached' : '+ Register Employee'}
              </button>
              ${token ? `<button onclick="deleteEvent(${ev.id})" class="px-3 py-2 rounded-xl bg-rose-950/80 hover:bg-rose-900 text-rose-300 text-xs border border-rose-800/50">Delete</button>` : ''}
            </div>
          </div>
        `;
        grid.appendChild(card);
      }
    }

    async function createEvent(e) {
      e.preventDefault();
      const payload = {
        title: document.getElementById('evTitle').value,
        location: document.getElementById('evLocation').value,
        event_date: document.getElementById('evDate').value,
        max_capacity: parseInt(document.getElementById('evCapacity').value, 10),
        description: document.getElementById('evDesc').value
      };
      const res = await fetch('/events', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'Authorization': 'Bearer ' + token },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.detail || 'Error creating event', true);
      e.target.reset();
      loadEvents();
      showToast('Event published successfully!');
    }

    async function deleteEvent(id) {
      const res = await fetch(`/events/${id}`, {
        method: 'DELETE',
        headers: { 'Authorization': 'Bearer ' + token }
      });
      if (!res.ok) return showToast('Failed to delete event', true);
      loadEvents();
      showToast('Event deleted.');
    }

    function openRegModal(id, title) {
      document.getElementById('regEventId').value = id;
      document.getElementById('regEventTitle').textContent = 'Event: ' + title;
      document.getElementById('regModal').classList.remove('hidden');
    }

    function closeRegModal() {
      document.getElementById('regModal').classList.add('hidden');
    }

    async function submitRegistration(e) {
      e.preventDefault();
      const id = document.getElementById('regEventId').value;
      const payload = {
        employee_name: document.getElementById('regName').value,
        employee_email: document.getElementById('regEmail').value
      };
      const res = await fetch(`/events/${id}/registrations`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      if (!res.ok) return showToast(data.detail || 'Registration failed', true);
      e.target.reset();
      closeRegModal();
      loadEvents();
      showToast('Employee registered successfully!');
    }

    function resetFilters() {
      document.getElementById('searchTitle').value = '';
      document.getElementById('searchDate').value = '';
      loadEvents();
    }

    updateAuthUI();
    loadEvents();
  </script>
</body>
</html>
"""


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