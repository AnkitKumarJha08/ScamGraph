from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

from app.core.config import settings
from app.database.session import Base, engine, SessionLocal

from app.models import User, ScamReport
from app.models.investigation import (
    HistoricalRecord,
    InvestigationCase,
    CaseEvidence,
)
from app.models.threat import HistoricalThreat  # noqa: F401
import models_capstone  # noqa: F401

# Import routers before create_all so ModerationAuditLog is registered on Base.metadata
from app.routers import (
    auth,
    verification,
    reports,
    admin,
    intelligence,
    moderation,
)
import trustcheck
import ingestion_service
from audit_service import seed_official_contacts, seed_default_data_sources


# Create database tables
Base.metadata.create_all(bind=engine)

# Seed curated official contacts and data sources idempotently
with SessionLocal() as _db:
    seed_official_contacts(_db)
    seed_default_data_sources(_db)


app = FastAPI(
    title="ScamGraph API",
    description="ScamGraph - AI-Assisted Cyber Fraud Intelligence and Investigation Platform",
    version="1.0.0",
)


allowed_origins = list(
    dict.fromkeys(
        origin
        for origin in [
            settings.frontend_origin,
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
        if origin
    )
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Register API routes
app.include_router(auth.router)
app.include_router(verification.router)
app.include_router(reports.router)
app.include_router(admin.router)
app.include_router(intelligence.router)
app.include_router(moderation.router)
app.include_router(trustcheck.router)
app.include_router(ingestion_service.router)


@app.get("/")
def home():
    return {
        "message": "Welcome to ScamGraph API",
        "status": "running",
        "documentation": "/docs",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
    }