from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, portal
from app.core.config import get_settings
from app.db.base import Base
from app.db.seed import seed_database
from app.db.session import SessionLocal, engine

# Ensure all models are imported before create_all
from app.db import models as _models  # noqa: F401

logging.basicConfig(level=logging.INFO)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Safe auto-init for SQLite zero-config startup (PostgreSQL also supported via Alembic)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="SENTINEX AI API",
    description="Multi-Role Predictive Business Risk Intelligence & LangGraph Multi-Agent Orchestrator",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(portal.router)
app.include_router(admin.router)


@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "agent_mode": settings.AGENT_MODE,
        "database": "sqlite" if settings.is_sqlite else "postgresql",
    }
