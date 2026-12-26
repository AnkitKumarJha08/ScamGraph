from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class DataSource(Base):
    __tablename__ = "data_sources"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    source_type = Column(String(50), nullable=False)  # feed, api, official_directory, fixture
    source_url = Column(String(500), nullable=True)
    terms_note = Column(Text, nullable=True)
    last_sync_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    import_jobs = relationship("ImportJob", back_populates="source")


class ImportJob(Base):
    __tablename__ = "import_jobs"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("data_sources.id"), nullable=False)
    started_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    status = Column(String(30), default="running", nullable=False)  # running, completed, failed
    records_seen = Column(Integer, default=0, nullable=False)
    inserted = Column(Integer, default=0, nullable=False)
    updated = Column(Integer, default=0, nullable=False)
    rejected = Column(Integer, default=0, nullable=False)
    error_summary = Column(Text, nullable=True)

    source = relationship("DataSource", back_populates="import_jobs")


class OfficialContact(Base):
    __tablename__ = "official_contacts"

    id = Column(Integer, primary_key=True, index=True)
    organization_name = Column(String(150), nullable=False)
    category = Column(String(60), nullable=False)  # bank, government, payment, telecom
    normalized_phone = Column(String(40), nullable=True, index=True)
    official_domain = Column(String(255), nullable=True, index=True)
    official_reference_url = Column(String(500), nullable=False)
    last_verified_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    notes = Column(Text, nullable=True)


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, nullable=True, index=True)
    action = Column(String(100), nullable=False, index=True)
    target_type = Column(String(60), nullable=False)
    target_id = Column(String(100), nullable=False)
    occurred_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    details = Column("metadata", JSON, nullable=True)