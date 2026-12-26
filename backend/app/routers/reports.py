from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies import get_current_user
from app.models.user import User
from app.models.report import ScamReport
from app.schemas import ReportIn, ReportOut

router = APIRouter(
    prefix="/api/reports",
    tags=["Scam Reports"],
)


@router.get("/public/latest")
def get_latest_approved_cases(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Returns all admin-approved community reports, newest first, visible to all users."""
    all_reports = (
        db.query(ScamReport)
        .order_by(ScamReport.created_at.desc())
        .all()
    )

    approved = []
    for r in all_reports:
        raw_status = getattr(r, "status", "")
        status_val = str(getattr(raw_status, "value", raw_status)).lower()
        if status_val == "approved":
            approved.append(r)

    total = len(approved)
    page = approved[offset : offset + limit]

    return {
        "total": total,
        "items": [
            {
                "id": r.id,
                "indicator": r.entity_value,
                "indicator_type": r.entity_type,
                "category": r.category,
                "description": r.description,
                "status": "approved",
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in page
        ],
    }


@router.post(
    "",
    response_model=ReportOut,
    status_code=201,
)
def create_report(
    payload: ReportIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    report = ScamReport(
        entity_type=payload.entity_type,
        entity_value=payload.entity_value.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        reporter_id=user.id,
    )

    db.add(report)
    db.commit()
    db.refresh(report)

    return report


@router.get("", response_model=list[ReportOut])
def list_reports(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    query = db.query(ScamReport)

    if user.role != "admin":
        query = query.filter(ScamReport.reporter_id == user.id)

    return query.order_by(ScamReport.created_at.desc()).all()