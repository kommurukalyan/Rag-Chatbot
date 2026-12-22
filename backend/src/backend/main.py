import logging
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db, security, service, store
from .config import BASE_DIR, settings
from .ingestion import load_and_chunk
from .llm import MODEL, PROVIDER, is_up
from .security import User, current_user, require_admin
from .vectorstore import kb

log = logging.getLogger("copilot")


@asynccontextmanager
async def lifespan(app: FastAPI):
    store.init()
    security.ensure_admin()
    yield


app = FastAPI(
    title="IT Support Agentic RAG Copilot",
    lifespan=lifespan,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.enable_docs else None,
)
app.add_middleware(security.SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
api = APIRouter(prefix="/api")


# ------------------------------------------------------------------ models
class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=200)


class ChatRequest(BaseModel):
    question: str = Field(max_length=5000)


class FeedbackRequest(BaseModel):
    request_id: int
    rating: Literal[1, -1]
    comment: str = Field(default="", max_length=500)


# ------------------------------------------------------------------ public
@api.get("/healthz")
def healthz():
    return {"status": "ok"}


@api.post("/auth/login")
def login(body: LoginRequest, request: Request):
    key = f"{security.client_ip(request)}|{body.username.lower()}"
    wait = security.login_limiter.retry_after(key, settings.login_max_failures, security.LOGIN_WINDOW_SECONDS)
    if wait:
        raise HTTPException(429, "Too many failed attempts. Try again later.", headers={"Retry-After": str(wait)})
    row = security.authenticate(body.username, body.password)
    if row is None:
        security.login_limiter.hit(key)
        store.log_guardrail(body.username[:64], "login_failed", security.client_ip(request))
        raise HTTPException(401, "Incorrect username or password.")
    security.login_limiter.reset(key)
    return {
        "token": security.create_token(row["username"], row["role"]),
        "username": row["username"],
        "role": row["role"],
        "expires_in": settings.token_ttl_minutes * 60,
    }


# ------------------------------------------------------------------ signed-in users
@api.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"username": user.username, "role": user.role}


@api.get("/health")
def health(user: User = Depends(current_user)):
    return {
        "status": "ok",
        "ollama": is_up(),
        "provider": PROVIDER,
        "model": MODEL,
        "embedding_model": settings.embedding_model,
        "kb_chunks": kb.count(),
        "database": db.status(),
    }


@api.post("/chat")
def chat(req: ChatRequest, user: User = Depends(current_user)):
    security.chat_limiter.enforce(user.username, settings.rate_limit_per_minute)
    try:
        result = service.ask(req.question, user.username)
    except Exception:
        raise HTTPException(502, "The assistant could not complete the request. Please try again.")
    return {
        "answer": result["answer"],
        "source_used": result["source_used"],
        "trace": result["trace"],
        "citations": result["citations"],
        "request_id": result["request_id"],
    }


@api.post("/feedback")
def feedback(body: FeedbackRequest, user: User = Depends(current_user)):
    try:
        store.add_feedback(user.username, body.request_id, body.rating, body.comment)
    except ValueError:
        raise HTTPException(404, "Request not found.")
    return {"ok": True}


# ------------------------------------------------------------------ admin only
@api.post("/ingest")
def ingest(file: UploadFile = File(...), admin: User = Depends(require_admin)):
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)  # never read more than the limit
    display_name, stored_name = security.validate_upload(file.filename, data)
    dest = settings.upload_dir / stored_name
    dest.write_bytes(data)
    n = kb.add(load_and_chunk(dest), source=display_name)
    store.log_guardrail(admin.username, "document_uploaded", display_name)
    return {"filename": display_name, "chunks_added": n}


@api.get("/admin/metrics")
def admin_metrics(days: int = 7, admin: User = Depends(require_admin)):
    return store.metrics(days)


app.include_router(api)

# Optional single-port mode: serve the built React app from FastAPI
dist = BASE_DIR.parent / "frontend" / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="ui")
