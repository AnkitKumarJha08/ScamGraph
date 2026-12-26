from datetime import datetime, timezone
from sqlalchemy.orm import Session

from models_capstone import AuditEvent, DataSource, OfficialContact


def log_audit_event(
    db: Session,
    action: str,
    target_type: str,
    target_id: str | int,
    actor_id: int | None = None,
    details: dict | None = None,
) -> AuditEvent:
    event = AuditEvent(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        details=details or {},
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


CURATED_OFFICIAL_CONTACTS = [
    {
        "organization_name": "National Cyber Crime Helpline (India)",
        "category": "government",
        "normalized_phone": "+911930",
        "official_domain": "cybercrime.gov.in",
        "official_reference_url": "https://cybercrime.gov.in/",
        "notes": "Official MHA helpline for reporting financial cyber fraud in India.",
    },
    {
        "organization_name": "State Bank of India (SBI) Customer Care",
        "category": "bank",
        "normalized_phone": "+9118001234",
        "official_domain": "sbi.co.in",
        "official_reference_url": "https://sbi.co.in/web/customer-care/addresses-and-helpline-nos-of-grievances-redressal-cell",
        "notes": "Published toll-free number. Caller ID can still be spoofed; always dial directly.",
    },
    {
        "organization_name": "HDFC Bank Customer Care",
        "category": "bank",
        "normalized_phone": "+9118001600",
        "official_domain": "hdfcbank.com",
        "official_reference_url": "https://www.hdfcbank.com/personal/need-help/contact-us",
        "notes": "Published toll-free support line.",
    },
    {
        "organization_name": "ICICI Bank Customer Care",
        "category": "bank",
        "normalized_phone": "+9118001080",
        "official_domain": "icicibank.com",
        "official_reference_url": "https://www.icicibank.com/customer-care",
        "notes": "Published toll-free support line.",
    },
]

DEFAULT_DATA_SOURCES = [
    {
        "name": "VirusTotal",
        "source_type": "api",
        "source_url": "https://www.virustotal.com/",
        "terms_note": "Public API v3 subject to rate limits and attribution.",
    },
    {
        "name": "IPQualityScore",
        "source_type": "api",
        "source_url": "https://www.ipqualityscore.com/",
        "terms_note": "URL reputation API subject to plan quota.",
    },
    {
        "name": "Veriphone",
        "source_type": "api",
        "source_url": "https://veriphone.io/",
        "terms_note": "Phone format and carrier validation API.",
    },
    {
        "name": "Official Contact Directory",
        "source_type": "official_directory",
        "source_url": "https://cybercrime.gov.in/",
        "terms_note": "Manually curated public official helpline and bank customer-care contacts.",
    },
    {
        "name": "ScamGraph Demo Fixture Feed",
        "source_type": "fixture",
        "source_url": "local://fixtures/demo_threats",
        "terms_note": "Clearly labeled synthetic demo intelligence for reproducible academic evaluation.",
    },
]


def seed_official_contacts(db: Session) -> None:
    if db.query(OfficialContact).count() > 0:
        return
    now = datetime.now(timezone.utc)
    for item in CURATED_OFFICIAL_CONTACTS:
        db.add(OfficialContact(last_verified_at=now, **item))
    db.commit()


def seed_default_data_sources(db: Session) -> None:
    existing_names = {row[0] for row in db.query(DataSource.name).all()}
    added = False
    for item in DEFAULT_DATA_SOURCES:
        if item["name"] not in existing_names:
            db.add(DataSource(**item))
            added = True
    if added:
        db.commit()