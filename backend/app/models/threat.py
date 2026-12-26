from datetime import datetime
from sqlalchemy import Column, DateTime, Integer, String, Text
from app.database.session import Base



class HistoricalThreat(Base):
    __tablename__ = "historical_threats"

    id = Column(Integer, primary_key=True, index=True)
    indicator_type = Column(String(20), nullable=False, index=True)  # "phone" or "website"
    indicator_value = Column(String(255), nullable=False, unique=True, index=True)
    category = Column(String(100), nullable=False)  # e.g., "Phishing", "KYC Fraud", "Job Scam"
    impersonated_brand = Column(String(120), nullable=True)  # e.g., "SBI", "Amazon", "India Post"
    severity = Column(String(20), nullable=False, default="high")  # "low", "medium", "high", "critical"
    report_count = Column(Integer, nullable=False, default=1)
    source = Column(String(120), nullable=False, default="ScamGraph Threat Feed")
    description = Column(Text, nullable=False)
    first_seen = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen = Column(DateTime, default=datetime.utcnow, nullable=False)