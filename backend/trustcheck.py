from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.investigation import HistoricalRecord
from models_capstone import DataSource, OfficialContact
from security_utils import normalize_indicator

router = APIRouter(prefix="/trustcheck", tags=["TrustCheck"])


def compute_explainable_assessment(
    indicator_type: str,
    normalized_value: str,
    records: list[HistoricalRecord],
    official_match: OfficialContact | None,
) -> dict:
    score = 0
    reasons = []

    adverse_records = [r for r in records if not r.is_official_directory]
    if adverse_records:
        unique_sources = {r.source_name for r in adverse_records}
        score += 35
        reasons.append(
            f"Matched {len(adverse_records)} historical record(s) across {len(unique_sources)} source(s)."
        )
        if len(unique_sources) > 1 or len(adverse_records) > 1:
            score += 20
            reasons.append("Multiple historical observations recorded for this indicator.")

    if indicator_type in ("url", "domain"):
        suspicious_keywords = ("login", "verify", "kyc", "update-bank", "free-gift", "urgent")
        if any(kw in normalized_value for kw in suspicious_keywords):
            score += 15
            reasons.append("URL/domain contains high-risk phishing keywords.")

    if official_match:
        score = max(0, score - 25)
        reasons.append(
            f"Matches curated official contact for {official_match.organization_name} "
            f"(note: caller ID/display names can still be spoofed)."
        )

    score = min(100, score)
    if score >= 75:
        level = "critical"
    elif score >= 50:
        level = "high"
    elif score >= 25:
        level = "medium"
    else:
        level = "low"
        if not reasons:
            reasons.append(
                "No adverse historical records found in configured sources; this does not guarantee safety."
            )

    return {
        "level": level,
        "score": score,
        "is_probability": False,
        "model_version": "rules-v1.0",
        "reasons": reasons,
    }


@router.get("/search")
def public_trustcheck_search(
    type: str = Query(..., pattern="^(url|domain|phone)$"),
    value: str = Query(..., min_length=3, max_length=512),
    db: Session = Depends(get_db),
):
    try:
        normalized_value, display_value = normalize_indicator(type, value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    candidates = list({normalized_value, display_value, display_value.lower()})
    records = (
        db.query(HistoricalRecord)
        .filter(
            HistoricalRecord.indicator_type == type,
            HistoricalRecord.indicator.in_(candidates),
        )
        .order_by(HistoricalRecord.observed_at.desc())
        .all()
    )

    official_match = None
    if type == "phone":
        official_match = (
            db.query(OfficialContact)
            .filter(OfficialContact.normalized_phone == normalized_value)
            .first()
        )
    elif type == "domain":
        official_match = (
            db.query(OfficialContact)
            .filter(OfficialContact.official_domain == normalized_value)
            .first()
        )

    assessment = compute_explainable_assessment(type, normalized_value, records, official_match)
    configured_sources = [s.name for s in db.query(DataSource).all()]

    return {
        "indicator": {
            "type": type,
            "normalized_value": normalized_value,
            "display_value": display_value,
        },
        "assessment": assessment,
        "official_directory_match": (
            {
                "organization": official_match.organization_name,
                "category": official_match.category,
                "reference_url": official_match.official_reference_url,
                "last_verified_at": (
                    official_match.last_verified_at.isoformat()
                    if official_match.last_verified_at
                    else None
                ),
                "warning": "Caller ID can be spoofed; verify via official channels.",
            }
            if official_match
            else None
        ),
        "history": {
            "count": len(records),
            "records": [
                {
                    "id": r.id,
                    "source": r.source_name,
                    "source_url": r.source_url,
                    "status": r.status,
                    "summary": r.summary,
                    "is_synthetic_demo": r.is_synthetic_demo,
                    "observed_at": r.observed_at.isoformat() if r.observed_at else None,
                    "ingested_at": r.ingested_at.isoformat() if r.ingested_at else None,
                }
                for r in records
            ],
            "coverage_note": "Only configured sources were checked. Absence of a match is not proof of safety.",
        },
        "sources_checked": configured_sources,
        "checked_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/official-directory")
def list_official_directory(db: Session = Depends(get_db)):
    contacts = db.query(OfficialContact).order_by(OfficialContact.organization_name.asc()).all()
    return [
        {
            "id": c.id,
            "organization_name": c.organization_name,
            "category": c.category,
            "normalized_phone": c.normalized_phone,
            "official_domain": c.official_domain,
            "official_reference_url": c.official_reference_url,
            "last_verified_at": c.last_verified_at.isoformat() if c.last_verified_at else None,
            "notes": c.notes,
        }
        for c in contacts
    ]