from datetime import datetime, timedelta
from app.database.session import Base
from app.database.session import Base, engine, SessionLocal
from app.models.threat import HistoricalThreat


SEED_THREATS = [
    {
        "indicator_type": "website",
        "indicator_value": "sbi-kyc-update-alert.example",
        "category": "Phishing",
        "impersonated_brand": "State Bank of India",
        "severity": "critical",
        "report_count": 48,
        "source": "Historical Threat Archive",
        "description": "Fake KYC verification portal requesting net banking credentials and OTPs.",
        "days_ago_first": 120,
        "days_ago_last": 2,
    },
    {
        "indicator_type": "website",
        "indicator_value": "indiapost-parcel-redelivery.example",
        "category": "Phishing",
        "impersonated_brand": "India Post",
        "severity": "high",
        "report_count": 31,
        "source": "Historical Threat Archive",
        "description": "SMS lure claiming a package is held and requesting a small card-payment fee.",
        "days_ago_first": 95,
        "days_ago_last": 5,
    },
    {
        "indicator_type": "website",
        "indicator_value": "amazon-lucky-draw-rewards.example",
        "category": "Prize Scam",
        "impersonated_brand": "Amazon",
        "severity": "high",
        "report_count": 22,
        "source": "Company Threat DB",
        "description": "Fake spin-the-wheel prize site collecting UPI IDs and personal phone numbers.",
        "days_ago_first": 70,
        "days_ago_last": 8,
    },
    {
        "indicator_type": "phone",
        "indicator_value": "9876501234",
        "category": "KYC Fraud",
        "impersonated_brand": "HDFC Bank",
        "severity": "critical",
        "report_count": 19,
        "source": "Historical Threat Archive",
        "description": "Automated and live calls warning of immediate account suspension unless OTP is shared.",
        "days_ago_first": 85,
        "days_ago_last": 1,
    },
    {
        "indicator_type": "phone",
        "indicator_value": "9123409876",
        "category": "Job Scam",
        "impersonated_brand": "Teleperformance / HR Desk",
        "severity": "medium",
        "report_count": 14,
        "source": "Company Threat DB",
        "description": "Part-time task/rating scam offering daily payouts after an upfront registration fee.",
        "days_ago_first": 60,
        "days_ago_last": 4,
    },
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    inserted = 0

    try:
        now = datetime.utcnow()
        for item in SEED_THREATS:
            exists = (
                db.query(HistoricalThreat)
                .filter(HistoricalThreat.indicator_value == item["indicator_value"])
                .first()
            )
            if exists:
                continue

            threat = HistoricalThreat(
                indicator_type=item["indicator_type"],
                indicator_value=item["indicator_value"],
                category=item["category"],
                impersonated_brand=item["impersonated_brand"],
                severity=item["severity"],
                report_count=item["report_count"],
                source=item["source"],
                description=item["description"],
                first_seen=now - timedelta(days=item["days_ago_first"]),
                last_seen=now - timedelta(days=item["days_ago_last"]),
            )
            db.add(threat)
            inserted += 1

        db.commit()
        print(f"Seed complete: inserted {inserted} historical threat record(s).")
    finally:
        db.close()


if __name__ == "__main__":
    seed()