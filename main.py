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
      <button onclick="closeRegModal()" class="absolute top-4 right-4