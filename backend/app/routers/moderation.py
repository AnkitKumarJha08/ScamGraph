from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Column, DateTime, Integer, String, Text, inspect
from sqlalchemy.orm import Session

from app.database.session import Base, get_db
from app.dependencies import require_admin
from app.models import ScamReport
from app.models.user import User
from app.models.investigation import HistoricalRecord
from app.services.intelligence import normalize_indicator

router = APIRouter(prefix="/api/moderation", tags=["Admin Moderation"])

VALID_ACTIONS = {
    "approve": "approved",
    "reject": "rejected",
    "dispute": "disputed",
    "merge": "merged",
    "pending": "pending",
}


class ModerationAuditLog(Base):
    __tablename__ = "moderation_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, index=True, nullable=False)
    action = Column(String(32), nullable=False)
    note = Column(Text, default="")
    merged_into_id = Column(Integer, nullable=True)
    created_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )


class ModerationDecision(BaseModel):
    action: str  # approve | reject | dispute | merge | pending
    note: str = ""
    merge_into_id: Optional[int] = None


def _detect_columns():
    mapper = inspect(ScamReport)
    attrs = {attr.key: attr.columns[0] for attr in mapper.column_attrs}

    def pick(candidates):
        for name in candidates:
            if name in attrs:
                return name
        return None

    return {
        "attrs": attrs,
        "id": pick(["id", "report_id"]),
        "indicator": pick(
            [
                "indicator",
                "entity_value",
                "value",
                "target",
                "identifier",
                "reported_value",
                "url",
                "website",
                "domain",
                "phone",
                "phone_number",
                "entity",
            ]
        ),
        "indicator_alt": pick(["phone", "phone_number", "website", "url", "domain"]),
        "type": pick(
            ["indicator_type", "entity_type", "report_type", "category", "type"]
        ),
        "status": pick(["status", "moderation_status", "review_status", "state"]),
        "description": pick(
            ["description", "reason", "details", "notes", "summary", "comment"]
        ),
        "created_at": pick(
            ["created_at", "submitted_at", "reported_at", "timestamp"]
        ),
    }


def _serialize(val):
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.isoformat()
    if hasattr(val, "value"):
        return str(val.value)
    if isinstance(val, (int, float, bool, str)):
        return val
    return str(val)


def _coerce_status(col_obj, target_status: str):
    col_type = col_obj.type
    if hasattr(col_type, "enum_class") and col_type.enum_class is not None:
        for member in col_type.enum_class:
            if (
                str(member.value).lower() == target_status.lower()
                or member.name.lower() == target_status.lower()
            ):
                return member
    if hasattr(col_type, "enums") and col_type.enums:
        for val in col_type.enums:
            if str(val).lower() == target_status.lower():
                return val
        fallback = {"disputed": "rejected", "merged": "rejected"}.get(
            target_status.lower()
        )
        if fallback:
            for val in col_type.enums:
                if str(val).lower() == fallback:
                    return val
    return target_status


def _extract_indicator(report, cols) -> str:
    ind_val = getattr(report, cols["indicator"], None) if cols["indicator"] else None
    if (
        not ind_val
        and cols["indicator_alt"]
        and cols["indicator_alt"] != cols["indicator"]
    ):
        ind_val = getattr(report, cols["indicator_alt"], None)
    return str(ind_val) if ind_val is not None else ""


@router.get("/reports")
def list_reports(
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    cols = _detect_columns()
    query = db.query(ScamReport)
    if cols["id"]:
        query = query.order_by(getattr(ScamReport, cols["id"]).desc())
    rows = query.all()

    logs = (
        db.query(ModerationAuditLog)
        .order_by(ModerationAuditLog.created_at.desc())
        .all()
    )
    logs_by_report: dict[int, list[dict]] = {}
    for log in logs:
        logs_by_report.setdefault(log.report_id, []).append(
            {
                "id": log.id,
                "action": log.action,
                "note": log.note,
                "merged_into_id": log.merged_into_id,
                "created_at": _serialize(log.created_at),
            }
        )

    results = []
    for row in rows:
        report_id = getattr(row, cols["id"]) if cols["id"] else None
        report_logs = logs_by_report.get(report_id, [])

        raw_status = (
            _serialize(getattr(row, cols["status"], None)) if cols["status"] else None
        )
        if report_logs and report_logs[0]["action"] in ("dispute", "merge"):
            effective_status = VALID_ACTIONS[report_logs[0]["action"]]
        elif raw_status:
            effective_status = str(raw_status).lower()
        elif report_logs:
            effective_status = VALID_ACTIONS.get(report_logs[0]["action"], "pending")
        else:
            effective_status = "pending"

        results.append(
            {
                "id": report_id,
                "indicator": _extract_indicator(row, cols) or "(unspecified)",
                "indicator_type": _serialize(
                    getattr(row, cols["type"], None) if cols["type"] else "unknown"
                ),
                "status": effective_status,
                "description": _serialize(
                    getattr(row, cols["description"], None)
                    if cols["description"]
                    else ""
                )
                or "",
                "created_at": _serialize(
                    getattr(row, cols["created_at"], None)
                    if cols["created_at"]
                    else None
                ),
                "audit_logs": report_logs,
            }
        )

    if status and status.lower() != "all":
        results = [r for r in results if r["status"] == status.lower()]

    return {
        "reports": results,
        "detected_columns": {
            "indicator": cols["indicator"],
            "status": cols["status"],
            "type": cols["type"],
            "description": cols["description"],
        },
    }


@router.patch("/reports/{report_id}")
def moderate_report(
    report_id: int,
    payload: ModerationDecision,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    action_key = payload.action.strip().lower()
    if action_key not in VALID_ACTIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid action. Choose one of: {', '.join(VALID_ACTIONS.keys())}",
        )

    cols = _detect_columns()
    if not cols["id"]:
        raise HTTPException(
            status_code=500, detail="Could not detect ID column on ScamReport."
        )

    id_col = getattr(ScamReport, cols["id"])
    report = db.query(ScamReport).filter(id_col == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found.")

    if action_key == "merge" and payload.merge_into_id == report_id:
        raise HTTPException(
            status_code=400, detail="Cannot merge a report into itself."
        )

    target_status = VALID_ACTIONS[action_key]

    if cols["status"]:
        col_obj = cols["attrs"][cols["status"]]
        coerced = _coerce_status(col_obj, target_status)
        setattr(report, cols["status"], coerced)

    now_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    note_text = payload.note.strip()
    audit_note = (
        f"{note_text} (by {admin.email})"
        if note_text
        else f"Reviewed by {admin.email}"
    )

    audit = ModerationAuditLog(
        report_id=report_id,
        action=action_key,
        note=audit_note,
        merged_into_id=payload.merge_into_id if action_key == "merge" else None,
        created_at=now_naive,
    )
    db.add(audit)

    # Sync approved/disputed decisions with HistoricalRecord so Verify updates live
    raw_indicator = _extract_indicator(report, cols)
    synced_to_timeline = False
    if raw_indicator:
        norm, ind_type = normalize_indicator(raw_indicator)
        source_tag = f"Moderated Community Report #{report_id}"
        existing = (
            db.query(HistoricalRecord)
            .filter(
                HistoricalRecord.indicator == norm,
                HistoricalRecord.source_name == source_tag,
            )
            .first()
        )
        desc = (
            getattr(report, cols["description"], "") if cols["description"] else ""
        ) or ""
        summary_text = (
            note_text
            or str(desc).strip()
            or "Community-submitted scam report approved via admin moderation."
        )

        if action_key == "approve":
            if existing:
                existing.status = "flagged"
                existing.summary = summary_text
            else:
                db.add(
                    HistoricalRecord(
                        indicator=norm,
                        indicator_type=ind_type,
                        source_name=source_tag,
                        status="flagged",
                        summary=summary_text,
                        is_official_directory=False,
                        is_synthetic_demo=False,
                        observed_at=now_naive,
                        ingested_at=now_naive,
                    )
                )
            synced_to_timeline = True
        elif action_key == "dispute":
            if existing:
                existing.status = "disputed"
                existing.summary = summary_text
                synced_to_timeline = True
        elif existing:
            db.delete(existing)

    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Failed to save moderation decision: {exc}"
        )

    return {
        "id": report_id,
        "action": action_key,
        "status": target_status,
        "moderated_by": admin.email,
        "synced_to_timeline": synced_to_timeline,
    }