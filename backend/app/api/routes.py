"""
API routes for the chatbot application.
Endpoints: /api/chat, /api/session/init, /api/session/clear, /api/schema, /api/health
"""

import uuid
import json
from datetime import datetime
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel, Field
from typing import Optional

from app.agents.database_agent import run_agent, clear_session
from app.tools.database_tools import get_schema as _get_schema_tool

router = APIRouter(prefix="/api")


# ── Pydantic schemas ──────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    session_id: str = Field(..., description="Unique session identifier")
    message: str    = Field(..., description="User's natural language query")

class ChatResponse(BaseModel):
    session_id: str
    message: str                        # assistant text response
    charts: list[str] = []             # base64 PNG chart images
    mermaid_diagrams: list[str] = []   # Mermaid DSL strings
    sql_queries: list[str] = []        # executed SQL (for transparency)
    timestamp: str

class SessionInitResponse(BaseModel):
    session_id: str
    message: str

class SessionClearRequest(BaseModel):
    session_id: str

class HealthResponse(BaseModel):
    status: str
    timestamp: str
    version: str = "1.0.0"


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Process a user's natural-language query through the LangChain agent.
    Returns the assistant's response with any embedded charts or diagrams.
    """
    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    try:
        result = await run_agent(
            session_id=request.session_id,
            user_message=request.message,
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Agent error: {str(e)}"
        )

    return ChatResponse(
        session_id=request.session_id,
        message=result["output"],
        charts=result.get("charts", []),
        mermaid_diagrams=result.get("mermaid_diagrams", []),
        sql_queries=result.get("sql_queries", []),
        timestamp=datetime.utcnow().isoformat(),
    )


@router.post("/session/init", response_model=SessionInitResponse)
async def init_session():
    """Create a new chat session and return its ID."""
    session_id = str(uuid.uuid4())
    return SessionInitResponse(
        session_id=session_id,
        message="Session initialized. You can now start querying the database!",
    )


@router.post("/session/clear")
async def clear_session_endpoint(request: SessionClearRequest):
    """Clear the conversation history for a session."""
    cleared = clear_session(request.session_id)
    return {
        "cleared": cleared,
        "message": "Session cleared." if cleared else "Session not found.",
    }


@router.get("/schema")
async def get_schema(table_name: Optional[str] = None):
    """Return the database schema as JSON."""
    try:
        raw = _get_schema_tool.invoke(table_name or "")
        return json.loads(raw)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Schema retrieval failed: {e}")


@router.get("/health", response_model=HealthResponse)
async def health():
    """Health check endpoint."""
    return HealthResponse(
        status="ok",
        timestamp=datetime.utcnow().isoformat(),
    )
