
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.dependencies import require_admin

from app.models.user import User
from app.models.report import ScamReport

from app.schemas import ModerateIn, ReportOut


router = APIRouter(
    prefix="/api/admin",
    tags=["Administration"]
)


@router.get(
    "/reports",
    response_model=list[ReportOut]
)
def all_reports(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    return db.query(ScamReport).order_by(
        ScamReport.created_at.desc()
    ).all()


@router.patch(
    "/reports/{report_id}",
    response_model=ReportOut
)
def moderate_report(
    report_id: int,
    payload: ModerateIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):

    report = db.query(ScamReport).filter(
        ScamReport.id == report_id
    ).first()

    if report is None:
        raise HTTPException(
            status_code=404,
            detail="Report not found"
        )

    report.status = payload.status

    db.commit()
    db.refresh(report)

    return report
