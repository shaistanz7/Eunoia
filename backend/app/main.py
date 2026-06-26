"""
FastAPI application entry point.
Handles CORS, router registration, static files, and startup DB initialization.
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from app.api.routes import router
from app.database.init_db import init_db


# ── Lifespan (startup / shutdown) ─────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize database on startup."""
    print("Starting AVIT iTech Chatbot API...")
    try:
        init_db()
    except Exception as e:
        print(f"Database initialization warning: {e}")
    yield
    print("Shutting down...")


# ── Application factory ───────────────────────────────────────────────────────

app = FastAPI(
    title="AVIT iTech AI Chatbot API",
    description=(
        "Conversational AI system for natural language database queries "
        "and dynamic visualization generation."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# ── CORS ──────────────────────────────────────────────────────────────────────

allowed_origins_env = os.getenv(
    "ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000"
)
allowed_origins = [o.strip() for o in allowed_origins_env.split(",")]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routes ────────────────────────────────────────────────────────────────────

app.include_router(router)

# ── Root endpoint ─────────────────────────────────────────────────────────────

# ── Static Files (React Build) ────────────────────────────────────────────────

build_dir = os.path.abspath(
    os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        "frontend",
        "build"
    )
)

if os.path.exists(build_dir):
    print(f"Serving frontend static files from: {build_dir}")
    app.mount("/", StaticFiles(directory=build_dir, html=True), name="static")
else:
    print(f"Warning: Frontend build directory not found at {build_dir}")


# ── Dev server entry point ────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=os.getenv("HOST", "0.0.0.0"),
        port=int(os.getenv("PORT", "8000")),
        reload=True,
    )
