import re
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.report import ScamReport
from app.models.threat import HistoricalThreat
from app.schemas import VerifyIn


router = APIRouter(
    prefix="/api/verify",
    tags=["Verification"],
)


def summarize_reports(db: Session, entity_type: str, value: str):
    reports = (
        db.query(ScamReport)
        .filter(
            ScamReport.entity_type == entity_type,
            ScamReport.entity_value == value,
            ScamReport.status == "approved",
        )
        .all()
    )

    threat = (
        db.query(HistoricalThreat)
        .filter(
            HistoricalThreat.indicator_type == entity_type,
            HistoricalThreat.indicator_value == value,
        )
        .first()
    )

    community_count = len(reports)
    historical_match = threat is not None
    historical_data = None

    if threat:
        historical_data = {
            "category": threat.category,
            "impersonated_brand": threat.impersonated_brand,
            "severity": threat.severity,
            "report_count": threat.report_count,
            "source": threat.source,
            "description": threat.description,
            "first_seen": threat.first_seen.isoformat() if threat.first_seen else None,
            "last_seen": threat.last_seen.isoformat() if threat.last_seen else None,
        }

    total_reports = community_count + (threat.report_count if threat else 0)
    has_signal = community_count > 0 or historical_match

    if historical_match and community_count > 0:
        message = (
            "Found in both the Historical Threat Database and approved community reports. "
            "Treat this entity as high risk."
        )
    elif historical_match:
        message = (
            f"Matched Historical Threat Database ({threat.category}, severity: {threat.severity}). "
            "This is a warning signal, not standalone proof."
        )
    elif community_count > 0:
        message = (
            "Approved community reports exist. "
            "This is a warning signal, not proof."
        )
    else:
        message = (
            "No approved reports or historical threats found. "
            "This does not mean the entity is safe."
        )

    return {
        "approved_reports": community_count,
        "historical_match": historical_match,
        "historical_threat": historical_data,
        "total_reports": total_reports,
        "risk_status": "reported" if has_signal else "no_known_reports",
        "message": message,
    }


@router.post("/website")
def verify_website(
    payload: VerifyIn,
    db: Session = Depends(get_db),
):
    raw = payload.value.strip()

    candidate = raw if "://" in raw else "https://" + raw
    parsed = urlparse(candidate)
    hostname = (parsed.hostname or "").lower().strip(".")

    if not hostname or "." not in hostname:
        raise HTTPException(
            status_code=422,
            detail="Invalid website URL",
        )

    indicators = []

    if parsed.scheme.lower() != "https":
        indicators.append("Website does not use HTTPS")

    if "@" in raw:
        indicators.append("URL contains an @ character")

    if len(hostname) > 60:
        indicators.append("Unusually long hostname")

    summary = summarize_reports(db, "website", hostname)

    if summary["historical_threat"]:
        ht = summary["historical_threat"]
        indicators.append(
            f"Historical threat match: {ht['category']} ({ht['severity']})"
        )
        if ht["impersonated_brand"]:
            indicators.append(
                f"Known impersonation target: {ht['impersonated_brand']}"
            )

    return {
        "entity_type": "website",
        "value": hostname,
        "format_valid": True,
        "indicators": indicators,
        **summary,
    }


@router.post("/phone")
def verify_phone(
    payload: VerifyIn,
    db: Session = Depends(get_db),
):
    number = re.sub(r"[\s()\-]", "", payload.value.strip())

    if not re.fullmatch(r"\+?[0-9]{7,15}", number):
        raise HTTPException(
            status_code=422,
            detail="Invalid phone number format",
        )

    indicators = []
    summary = summarize_reports(db, "phone", number)

    if summary["historical_threat"]:
        ht = summary["historical_threat"]
        indicators.append(
            f"Historical threat match: {ht['category']} ({ht['severity']})"
        )
        if ht["impersonated_brand"]:
            indicators.append(
                f"Known impersonation target: {ht['impersonated_brand']}"
            )

    return {
        "entity_type": "phone",
        "value": number,
        "format_valid": True,
        "indicators": indicators,
        **summary,
    }