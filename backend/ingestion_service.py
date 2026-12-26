import csv
import io
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
import requests
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies import require_admin
from app.models.investigation import HistoricalRecord, InvestigationCase
from app.models.user import User
from audit_service import log_audit_event
from models_capstone import AuditEvent, DataSource, ImportJob
from neo4j_service import (
    compute_networkx_metrics,
    query_neo4j_neighborhood,
    sync_historical_record_to_neo4j,
)
from security_utils import normalize_indicator

router = APIRouter(tags=["Ingestion, Audit & Graph"])


SYNTHETIC_FIXTURE_RECORDS = [
    {
        "indicator_type": "domain",
        "indicator": "sbi-kyc-urgent-verify.test",
        "status": "flagged",
        "summary": "Synthetic demo phishing domain mimicking bank KYC verification.",
        "days_ago": 18,
    },
    {
        "indicator_type": "url",
        "indicator": "https://sbi-kyc-urgent-verify.test/login?campaign=kyc2026",
        "status": "flagged",
        "summary": "Synthetic demo credential-harvesting URL linked to SMS phishing campaign.",
        "days_ago": 10,
    },
    {
        "indicator_type": "phone",
        "indicator": "+919876543210",
        "status": "flagged",
        "summary": "Synthetic demo callback number associated with fake bank KYC calls.",
        "days_ago": 7,
    },
    {
        "indicator_type": "domain",
        "indicator": "upi-refund-claim-now.test",
        "status": "flagged",
        "summary": "Synthetic demo domain used in fake UPI cashback/refund scam reports.",
        "days_ago": 4,
    },
]


def _get_or_create_source(db: Session, name: str, source_type: str, source_url: str, terms_note: str) -> DataSource:
    source = db.query(DataSource).filter(DataSource.name == name).first()
    if not source:
        source = DataSource(
            name=name,
            source_type=source_type,
            source_url=source_url,
            terms_note=terms_note,
        )
        db.add(source)
        db.commit()
        db.refresh(source)
    return source


def _upsert_historical_record(
    db: Session,
    indicator: str,
    indicator_type: str,
    source_name: str,
    source_url: str | None,
    status: str,
    summary: str,
    observed_at: datetime,
    is_synthetic_demo: bool,
) -> tuple[str, HistoricalRecord]:
    existing = (
        db.query(HistoricalRecord)
        .filter(
            HistoricalRecord.indicator == indicator,
            HistoricalRecord.indicator_type == indicator_type,
            HistoricalRecord.source_name == source_name,
        )
        .first()
    )
    if existing:
        existing.status = status
        existing.summary = summary
        existing.ingested_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.flush()
        return "updated", existing

    rec = HistoricalRecord(
        indicator=indicator,
        indicator_type=indicator_type,
        source_name=source_name,
        source_url=source_url,
        status=status,
        summary=summary,
        is_official_directory=False,
        is_synthetic_demo=is_synthetic_demo,
        observed_at=observed_at,
        ingested_at=datetime.now(timezone.utc).replace(tzinfo=None),
    )
    db.add(rec)
    db.flush()
    return "inserted", rec


@router.post("/admin/import-jobs/{source_key}")
def run_import_job(
    source_key: str,
    limit: int = Query(default=25, ge=1, le=200),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    key = source_key.strip().lower()
    if key not in ("fixture", "urlhaus"):
        raise HTTPException(
            status_code=400,
            detail="Unsupported source_key. Use 'fixture' (synthetic demo) or 'urlhaus' (abuse.ch public feed).",
        )

    if key == "fixture":
        source = _get_or_create_source(
            db,
            name="ScamGraph Demo Fixture Feed",
            source_type="fixture",
            source_url="local://fixtures/demo_threats",
            terms_note="Clearly labeled synthetic demo data for reproducible academic testing.",
        )
    else:
        source = _get_or_create_source(
            db,
            name="URLhaus (abuse.ch)",
            source_type="feed",
            source_url="https://urlhaus.abuse.ch/downloads/csv_recent/",
            terms_note="Public abuse.ch URLhaus recent feed (CC0); respect fair-use limits.",
        )

    job = ImportJob(source_id=source.id, status="running")
    db.add(job)
    db.commit()
    db.refresh(job)

    seen = inserted = updated = rejected = 0
    error_summary = None

    try:
        if key == "fixture":
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            for item in SYNTHETIC_FIXTURE_RECORDS[:limit]:
                seen += 1
                try:
                    norm, _ = normalize_indicator(item["indicator_type"], item["indicator"])
                    obs = now - timedelta(days=item["days_ago"])
                    action, rec = _upsert_historical_record(
                        db=db,
                        indicator=norm,
                        indicator_type=item["indicator_type"],
                        source_name=source.name,
                        source_url=source.source_url,
                        status=item["status"],
                        summary=item["summary"],
                        observed_at=obs,
                        is_synthetic_demo=True,
                    )
                    if action == "inserted":
                        inserted += 1
                    else:
                        updated += 1
                    sync_historical_record_to_neo4j(
                        indicator=norm,
                        indicator_type=item["indicator_type"],
                        record_id=rec.id,
                        source_name=source.name,
                        status=rec.status,
                        observed_at=obs.isoformat(),
                    )
                except Exception:
                    rejected += 1

        else:
            resp = requests.get("https://urlhaus.abuse.ch/downloads/csv_recent/", timeout=10)
            resp.raise_for_status()
            lines = [ln for ln in resp.text.splitlines() if ln and not ln.startswith("#")]
            reader = csv.reader(io.StringIO("\n".join(lines)))

            for row in reader:
                if seen >= limit:
                    break
                if len(row) < 6:
                    rejected += 1
                    continue
                seen += 1
                raw_date, raw_url, url_status, threat = row[1], row[2], row[3], row[5]
                try:
                    norm, _ = normalize_indicator("url", raw_url)
                    try:
                        obs = datetime.strptime(raw_date.strip(), "%Y-%m-%d %H:%M:%S")
                    except ValueError:
                        obs = datetime.now(timezone.utc).replace(tzinfo=None)

                    action, rec = _upsert_historical_record(
                        db=db,
                        indicator=norm,
                        indicator_type="url",
                        source_name=source.name,
                        source_url=row[7] if len(row) > 7 else source.source_url,
                        status=url_status or "listed",
                        summary=f"URLhaus feed listing ({threat or 'malware_download'}, status: {url_status}).",
                        observed_at=obs,
                        is_synthetic_demo=False,
                    )
                    if action == "inserted":
                        inserted += 1
                    else:
                        updated += 1
                    sync_historical_record_to_neo4j(
                        indicator=norm,
                        indicator_type="url",
                        record_id=rec.id,
                        source_name=source.name,
                        status=rec.status,
                        observed_at=obs.isoformat(),
                    )
                except Exception:
                    rejected += 1

        job.status = "completed"
        source.last_sync_at = datetime.now(timezone.utc)
    except Exception as exc:
        job.status = "failed"
        error_summary = str(exc)

    job.records_seen = seen
    job.inserted = inserted
    job.updated = updated
    job.rejected = rejected
    job.error_summary = error_summary
    job.completed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(job)

    log_audit_event(
        db=db,
        actor_id=admin.id,
        action="import_job.run",
        target_type="import_job",
        target_id=job.id,
        details={
            "source": source.name,
            "status": job.status,
            "seen": seen,
            "inserted": inserted,
            "updated": updated,
            "rejected": rejected,
        },
    )

    return {
        "job_id": job.id,
        "source": source.name,
        "status": job.status,
        "records_seen": job.records_seen,
        "inserted": job.inserted,
        "updated": job.updated,
        "rejected": job.rejected,
        "error_summary": job.error_summary,
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


@router.get("/admin/import-jobs")
def list_import_jobs(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    jobs = db.query(ImportJob).order_by(ImportJob.started_at.desc()).limit(limit).all()
    return [
        {
            "job_id": j.id,
            "source": j.source.name if j.source else "unknown",
            "status": j.status,
            "records_seen": j.records_seen,
            "inserted": j.inserted,
            "updated": j.updated,
            "rejected": j.rejected,
            "error_summary": j.error_summary,
            "started_at": j.started_at.isoformat() if j.started_at else None,
            "completed_at": j.completed_at.isoformat() if j.completed_at else None,
        }
        for j in jobs
    ]


@router.get("/admin/audit-events")
def list_audit_events(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    events = db.query(AuditEvent).order_by(AuditEvent.occurred_at.desc()).limit(limit).all()
    return [
        {
            "id": e.id,
            "actor_id": e.actor_id,
            "action": e.action,
            "target_type": e.target_type,
            "target_id": e.target_id,
            "occurred_at": e.occurred_at.isoformat() if e.occurred_at else None,
            "metadata": e.details,
        }
        for e in events
    ]


@router.get("/graph/indicator")
def get_indicator_graph(
    type: str = Query(..., pattern="^(url|domain|phone)$"),
    value: str = Query(..., min_length=3, max_length=512),
    db: Session = Depends(get_db),
):
    try:
        norm, _ = normalize_indicator(type, value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # 1. Try Neo4j first if configured and reachable
    neo4j_result = query_neo4j_neighborhood(norm)
    if neo4j_result and neo4j_result["nodes"]:
        return {
            "indicator": norm,
            "disclaimer": "Graph relationships show documented associations, not proof of ownership or wrongdoing.",
            **neo4j_result,
        }

    # 2. Fallback: build provenance graph from SQLAlchemy + NetworkX analytics
    nodes: list[dict] = [{"id": f"ind:{norm}", "type": "Indicator", "label": norm}]
    edges: list[dict] = []
    seen_nodes = {f"ind:{norm}"}

    records = (
        db.query(HistoricalRecord)
        .filter(HistoricalRecord.indicator == norm)
        .order_by(HistoricalRecord.observed_at.desc())
        .all()
    )
    for rec in records:
        rec_id = f"rec:{rec.id}"
        src_id = f"src:{rec.source_name}"
        if rec_id not in seen_nodes:
            nodes.append(
                {
                    "id": rec_id,
                    "type": "HistoricalRecord",
                    "label": f"{rec.status} ({rec.observed_at.date() if rec.observed_at else 'n/a'})",
                }
            )
            seen_nodes.add(rec_id)
        if src_id not in seen_nodes:
            nodes.append({"id": src_id, "type": "DataSource", "label": rec.source_name})
            seen_nodes.add(src_id)

        edges.append(
            {
                "id": f"e:ind-rec-{rec.id}",
                "source": f"ind:{norm}",
                "target": rec_id,
                "relationship": "HAS_RECORD",
                "properties": {"observed_at": rec.observed_at.isoformat() if rec.observed_at else None},
            }
        )
        edges.append(
            {
                "id": f"e:rec-src-{rec.id}",
                "source": rec_id,
                "target": src_id,
                "relationship": "FROM_SOURCE",
                "properties": {"source_name": rec.source_name},
            }
        )

    cases = (
        db.query(InvestigationCase)
        .filter(InvestigationCase.linked_indicators.ilike(f"%{norm.lstrip('+')}%"))
        .all()
    )
    for case in cases:
        cid = f"case:{case.id}"
        if cid not in seen_nodes:
            nodes.append({"id": cid, "type": "Case", "label": case.title})
            seen_nodes.add(cid)
        edges.append(
            {
                "id": f"e:case-ind-{case.id}",
                "source": cid,
                "target": f"ind:{norm}",
                "relationship": "INVESTIGATES",
                "properties": {"case_status": case.status},
            }
        )

    metrics = compute_networkx_metrics(nodes, edges)
    return {
        "indicator": norm,
        "engine": "sqlalchemy+networkx (neo4j fallback)",
        "disclaimer": "Graph relationships show documented associations, not proof of ownership or wrongdoing.",
        "nodes": nodes,
        "edges": edges,
        "metrics": metrics,
    }