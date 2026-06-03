"""
Main FastAPI application — production-ready with auth, matching, rate limiting.
"""

import os
import time
from collections import defaultdict
from fastapi import FastAPI, Request, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.api.routes import router
from app.api.auth_routes import auth_router
from app.api.match_routes import match_router
from app.database.models import init_db
from app.auth.auth import _ensure_default_admin

os.makedirs("data", exist_ok=True)
init_db()
_ensure_default_admin()

app = FastAPI(
    title="ShipMail AI — Shipping Email Segregation",
    description="Classifies shipping emails and extracts structured commercial data. No LLMs.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

# GZip compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiter — 120 req/min per IP
_rate_store: dict = defaultdict(list)
RATE_LIMIT  = 120
RATE_WINDOW = 60

class RateLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path.startswith("/static") or path in ("/health", "/"):
            return await call_next(request)
        ip  = request.client.host if request.client else "unknown"
        now = time.time()
        _rate_store[ip] = [t for t in _rate_store[ip] if now - t < RATE_WINDOW]
        if len(_rate_store[ip]) >= RATE_LIMIT:
            raise HTTPException(status_code=429, detail="Rate limit exceeded.")
        _rate_store[ip].append(now)
        return await call_next(request)

app.add_middleware(RateLimitMiddleware)

# Static files + templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Routers
app.include_router(router,      prefix="/api",       tags=["Email Processing"])
app.include_router(auth_router, prefix="/api/auth",  tags=["Authentication"])
app.include_router(match_router,prefix="/api/match", tags=["Matching Engine"])


@app.get("/", include_in_schema=False)
async def landing(request: Request):
    return templates.TemplateResponse(request, "landing.html")


@app.get("/login", include_in_schema=False)
async def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html")


@app.get("/dashboard", include_in_schema=False)
async def dashboard(request: Request):
    return templates.TemplateResponse(request, "index.html")


@app.get("/health")
def health():
    from app.database.models import SessionLocal
    from sqlalchemy import text
    db_ok = True
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
    except Exception:
        db_ok = False
    return {
        "status": "ok",
        "database": "ok" if db_ok else "error",
        "rate_limit": f"{RATE_LIMIT} req/{RATE_WINDOW}s per IP",
    }
