from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from app.database.session import Base


class HistoricalRecord(Base):
    __tablename__ = "historical_records"

    id = Column(Integer, primary_key=True, index=True)
    indicator = Column(String(255), index=True, nullable=False)
    indicator_type = Column(String(32), nullable=False)  # "url", "domain", "phone"
    source_name = Column(String(128), nullable=False)
    source_url = Column(String(512), nullable=True)
    status = Column(String(64), default="observed")  # "flagged", "official_verified", "disputed"
    summary = Column(Text, nullable=False)
    is_official_directory = Column(Boolean, default=False)
    is_synthetic_demo = Column(Boolean, default=True)
    observed_at = Column(DateTime, default=datetime.utcnow)
    ingested_at = Column(DateTime, default=datetime.utcnow)


class InvestigationCase(Base):
    __tablename__ = "investigation_cases"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), nullable=False)
    status = Column(String(64), default="open")  # "open", "in_review", "closed"
    linked_indicators = Column(Text, default="")  # comma-separated normalized indicators
    notes = Column(Text, default="")
    created_by = Column(String(128), default="analyst")
    created_at = Column(DateTime, default=datetime.utcnow)

    evidences = relationship("CaseEvidence", back_populates="case", cascade="all, delete-orphan")


class CaseEvidence(Base):
    __tablename__ = "case_evidences"

    id = Column(Integer, primary_key=True, index=True)
    case_id = Column(Integer, ForeignKey("investigation_cases.id"), nullable=False)
    filename = Column(String(255), nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    description = Column(Text, default="")
    uploaded_at = Column(DateTime, default=datetime.utcnow)

    case = relationship("InvestigationCase", back_populates="evidences")