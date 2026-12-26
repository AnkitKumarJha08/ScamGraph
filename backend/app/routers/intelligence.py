from datetime import datetime, timedelta, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies import require_admin
from app.models import ScamReport
from app.models.user import User
from app.models.investigation import HistoricalRecord, InvestigationCase, CaseEvidence
from app.models.threat import HistoricalThreat
from app.services.intelligence import (
    normalize_indicator,
    evaluate_risk,
    build_indicator_graph,
    compute_sha256,
    generate_case_pdf,
)
from app.services.threat_intel_api import (
    check_domain_virustotal,
    check_phone_veriphone,
)
from audit_service import log_audit_event
from neo4j_service import sync_case_to_neo4j, sync_historical_record_to_neo4j

router = APIRouter(prefix="/api/intelligence", tags=["Intelligence & Cases"])

ALLOWED_EVIDENCE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".pdf",
    ".txt",
    ".csv",
    ".json",
    ".eml",
    ".log",
}
MAX_EVIDENCE_BYTES = 10 * 1024 * 1024  # 10 MB


class CaseCreate(BaseModel):
    title: str
    linked_indicators: str = ""
    notes: str = ""


@router.get("/analyze")
def analyze_indicator(indicator: str, db: Session = Depends(get_db)):
    norm, ind_type = normalize_indicator(indicator)

    history = (
        db.query(HistoricalRecord)
        .filter(HistoricalRecord.indicator == norm)
        .order_by(HistoricalRecord.observed_at.asc())
        .all()
    )

    lookup = norm.lstrip("+") if ind_type == "phone" else norm

    # Query Historical / Company Threat Database
    historical_threats = (
        db.query(HistoricalThreat)
        .filter(
            or_(
                HistoricalThreat.indicator_value == norm,
                HistoricalThreat.indicator_value == lookup,
            )
        )
        .all()
    )

    # Query Live External Threat Intelligence APIs
    live_intel = None
    if ind_type in ("domain", "url"):
        live_intel = check_domain_virustotal(norm)
    elif ind_type == "phone":
        live_intel = check_phone_veriphone(norm)

    # Count only approved community reports
    report_count = 0
    field_name = (
        "entity_value"
        if hasattr(ScamReport, "entity_value")
        else ("indicator" if hasattr(ScamReport, "indicator") else None)
    )
    if field_name:
        matching_reports = (
            db.query(ScamReport)
            .filter(getattr(ScamReport, field_name).ilike(f"%{lookup}%"))
            .all()
        )
        for r in matching_reports:
            raw_status = getattr(r, "status", "approved")
            status_val = str(getattr(raw_status, "value", raw_status)).lower()
            if status_val == "approved":
                report_count += 1

    cases = (
        db.query(InvestigationCase)
        .filter(InvestigationCase.linked_indicators.ilike(f"%{lookup}%"))
        .all()
    )

    risk = evaluate_risk(
        norm,
        ind_type,
        history,
        report_count,
        historical_threats,
        live_intel,
    )
    graph = build_indicator_graph(
        norm,
        history,
        cases,
        report_count,
        historical_threats,
        live_intel,
    )

    timeline = [
        {
            "id": r.id,
            "source_name": r.source_name,
            "source_url": r.source_url,
            "status": r.status,
            "summary": r.summary,
            "is_official_directory": r.is_official_directory,
            "is_synthetic_demo": r.is_synthetic_demo,
            "observed_at": r.observed_at.isoformat(),
        }
        for r in history
    ]

    for t in historical_threats:
        brand_note = f" Impersonated brand: {t.impersonated_brand}." if t.impersonated_brand else ""
        if t.first_seen:
            timeline.append(
                {
                    "id": f"threat-{t.id}-first",
                    "source_name": t.source,
                    "source_url": None,
                    "status": "flagged",
                    "summary": (
                        f"[First Seen] {t.category} ({t.severity.upper()}): {t.description}"
                        f"{brand_note} Total reports: {t.report_count}."
                    ),
                    "is_official_directory": False,
                    "is_synthetic_demo": False,
                    "observed_at": t.first_seen.isoformat(),
                }
            )
        if t.last_seen and t.last_seen != t.first_seen:
            timeline.append(
                {
                    "id": f"threat-{t.id}-last",
                    "source_name": t.source,
                    "source_url": None,
                    "status": "flagged",
                    "summary": (
                        f"[Last Seen] {t.category} ({t.severity.upper()}): "
                        f"Active threat record ({t.report_count} report(s))."
                    ),
                    "is_official_directory": False,
                    "is_synthetic_demo": False,
                    "observed_at": t.last_seen.isoformat(),
                }
            )

    if live_intel:
        provider = live_intel.get("provider", "Live Threat API")
        is_flagged = False
        if provider == "VirusTotal":
            is_flagged = live_intel.get("malicious", 0) > 0 or live_intel.get("suspicious", 0) >= 2
        elif provider == "Veriphone":
            phone_type = (live_intel.get("phone_type") or "").lower()
            is_flagged = (not live_intel.get("valid", True)) or ("voip" in phone_type)

        timeline.append(
            {
                "id": f"live-{provider.lower()}",
                "source_name": f"{provider} (Live API)",
                "source_url": None,
                "status": "flagged" if is_flagged else "checked",
                "summary": live_intel["summary"],
                "is_official_directory": False,
                "is_synthetic_demo": False,
                "observed_at": datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),
            }
        )

    timeline.sort(key=lambda item: item["observed_at"])

    return {
        "normalized_indicator": norm,
        "risk": risk,
        "live_intel": live_intel,
        "first_seen": timeline[0]["observed_at"] if timeline else None,
        "last_seen": timeline[-1]["observed_at"] if timeline else None,
        "timeline": timeline,
        "graph": graph,
    }


@router.get("/cases")
def list_cases(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    cases = db.query(InvestigationCase).order_by(InvestigationCase.created_at.desc()).all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "status": c.status,
            "linked_indicators": c.linked_indicators,
            "notes": c.notes,
            "created_by": c.created_by,
            "created_at": c.created_at.isoformat(),
            "evidence_count": len(c.evidences),
            "evidences": [
                {
                    "id": e.id,
                    "filename": e.filename,
                    "sha256_hash": e.sha256_hash,
                    "description": e.description,
                }
                for e in c.evidences
            ],
        }
        for c in cases
    ]


@router.post("/cases")
def create_case(
    payload: CaseCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    case = InvestigationCase(
        title=payload.title,
        linked_indicators=payload.linked_indicators,
        notes=payload.notes,
        created_by=admin.email,
    )
    db.add(case)
    db.commit()
    db.refresh(case)

    indicators = [i.strip() for i in payload.linked_indicators.split(",") if i.strip()]
    neo4j_synced = sync_case_to_neo4j(
        case_id=case.id,
        title=case.title,
        status=case.status,
        linked_indicators=indicators,
        created_at=case.created_at.isoformat(),
    )

    log_audit_event(
        db=db,
        actor_id=admin.id,
        action="case.create",
        target_type="case",
        target_id=case.id,
        details={"title": case.title, "neo4j_synced": neo4j_synced},
    )

    return {
        "id": case.id,
        "title": case.title,
        "status": case.status,
        "neo4j_synced": neo4j_synced,
    }


@router.post("/cases/{case_id}/evidence")
async def upload_evidence(
    case_id: int,
    description: str = Form("Case evidence"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    case = db.query(InvestigationCase).filter(InvestigationCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    original_name = Path(file.filename or "evidence.bin").name
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EVIDENCE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported evidence file type '{ext}'. Allowed: {sorted(ALLOWED_EVIDENCE_EXTENSIONS)}",
        )

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded evidence file is empty")
    if len(content) > MAX_EVIDENCE_BYTES:
        raise HTTPException(status_code=413, detail="Evidence file exceeds maximum allowed size of 10 MB")

    digest = compute_sha256(content)
    ev = CaseEvidence(
        case_id=case_id,
        filename=original_name,
        sha256_hash=digest,
        description=description,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)

    log_audit_event(
        db=db,
        actor_id=admin.id,
        action="case.upload_evidence",
        target_type="case_evidence",
        target_id=ev.id,
        details={"case_id": case_id, "filename": original_name, "sha256": digest},
    )

    return {"id": ev.id, "filename": ev.filename, "sha256_hash": ev.sha256_hash}


@router.get("/cases/{case_id}/export-pdf")
def export_case_pdf(
    case_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    case = db.query(InvestigationCase).filter(InvestigationCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    pdf_bytes = generate_case_pdf(case, case.evidences)

    log_audit_event(
        db=db,
        actor_id=admin.id,
        action="case.export_pdf",
        target_type="case",
        target_id=case.id,
        details={"evidence_count": len(case.evidences)},
    )

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="ScamGraph_Case_{case.id}.pdf"'},
    )


@router.post("/seed-demo")
def seed_demo_data(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if db.query(HistoricalRecord).count() > 0:
        return {"message": "Demo data already seeded."}

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    records = [
        HistoricalRecord(
            indicator="sbi-kyc-urgent-verify.example",
            indicator_type="domain",
            source_name="Public Phishing Feed (Synthetic Demo)",
            source_url="https://example.org/threat-feed/101",
            status="flagged",
            summary="Reported phishing page impersonating bank KYC verification.",
            observed_at=now - timedelta(days=14),
        ),
        HistoricalRecord(
            indicator="sbi-kyc-urgent-verify.example",
            indicator_type="domain",
            source_name="Community Threat Watch (Synthetic Demo)",
            source_url="https://example.org/community/204",
            status="flagged",
            summary="Multiple users reported SMS links redirecting to credential harvester.",
            observed_at=now - timedelta(days=2),
        ),
        HistoricalRecord(
            indicator="+919876543210",
            indicator_type="phone",
            source_name="Public Scam Number Registry (Synthetic Demo)",
            status="flagged",
            summary="Associated with fake KYC update calls linked to sbi-kyc-urgent-verify.example.",
            observed_at=now - timedelta(days=5),
        ),
        HistoricalRecord(
            indicator="onlinesbi.sbi",
            indicator_type="domain",
            source_name="Official Bank Contact Directory",
            source_url="https://sbi.co.in",
            status="official_verified",
            summary="Curated official banking portal domain.",
            is_official_directory=True,
            is_synthetic_demo=False,
            observed_at=now - timedelta(days=120),
        ),
    ]
    db.add_all(records)

    demo_case = InvestigationCase(
        title="KYC Phishing Cluster Investigation (Demo)",
        status="open",
        linked_indicators="sbi-kyc-urgent-verify.example, +919876543210",
        notes="Synthetic demo case linking a phishing domain and a callback phone number.",
        created_by=admin.email,
    )
    db.add(demo_case)
    db.commit()
    db.refresh(demo_case)

    for rec in records:
        sync_historical_record_to_neo4j(
            indicator=rec.indicator,
            indicator_type=rec.indicator_type,
            record_id=rec.id,
            source_name=rec.source_name,
            status=rec.status,
            observed_at=rec.observed_at.isoformat(),
        )
    sync_case_to_neo4j(
        case_id=demo_case.id,
        title=demo_case.title,
        status=demo_case.status,
        linked_indicators=["sbi-kyc-urgent-verify.example", "+919876543210"],
        created_at=demo_case.created_at.isoformat(),
    )

    log_audit_event(
        db=db,
        actor_id=admin.id,
        action="demo.seed",
        target_type="system",
        target_id="seed-demo",
        details={"records_created": len(records), "case_id": demo_case.id},
    )

    return {"message": "Synthetic demo data seeded successfully."}