"""
Report endpoints.

GET /api/jobs/{job_id}/reports       — list all reports for a job
GET /api/jobs/{job_id}/reports/{id}  — get full report content
GET /api/jobs/{job_id}/report.pdf    — download comprehensive PDF report
"""
from fastapi import APIRouter, Depends, HTTPException

from app.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.report import ReportResponse, ReportListResponse
from app.services.report_service import ReportService

router = APIRouter(prefix="/api/jobs", tags=["reports"])


@router.get("/{job_id}/reports", response_model=ReportListResponse)
async def list_reports(job_id: str, db=Depends(get_db)):
    """List all reports for a job (without full structured_content)."""
    service = ReportService(db)
    reports = await service.get_reports_for_job(job_id)
    return ReportListResponse(
        items=[ReportResponse.model_validate(r) for r in reports],
        total=len(reports),
    )


@router.get("/{job_id}/reports/{report_id}", response_model=ReportResponse)
async def get_report(job_id: str, report_id: str, db=Depends(get_db)):
    """Get a single report with full structured_content."""
    service = ReportService(db)
    report = await service.get_report(report_id)
    if not report or report.job_id != job_id:
        raise HTTPException(status_code=404, detail="Report not found")
    return ReportResponse.model_validate(report)


@router.get("/{job_id}/report.pdf")
async def download_report_pdf(
    job_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate and download a comprehensive PDF report for a job."""
    from fastapi.responses import Response
    from app.services.pdf_service import generate_report_pdf
    from app.services.job_service import JobService

    service = JobService(db)
    job = await service.get_job(job_id, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    job_data = {
        "job": {
            "company_name": job.company_name,
            "website": job.website,
            "research_goal": job.research_goal,
            "status": job.status.value if hasattr(job.status, "value") else job.status,
        },
        "target_company": (
            {
                "name": job.target_company.name,
                "website": job.target_company.website,
                "messaging": job.target_company.messaging,
                "services": job.target_company.services,
                "positioning": job.target_company.positioning,
            } if job.target_company else None
        ),
        "competitors": [
            {
                "name": c.name,
                "website": c.website,
                "description": c.description,
                "relevance_score": c.relevance_score,
                "metrics": c.metrics,
                "messaging": c.messaging,
                "services": c.services,
                "positioning": c.positioning,
            }
            for c in (job.competitors or [])
        ],
        "insights": [
            {
                "category": i.category.value if hasattr(i.category, "value") else i.category,
                "severity": i.severity.value if hasattr(i.severity, "value") else i.severity,
                "title": i.title,
                "summary": i.summary,
                "evidence": i.evidence,
            }
            for i in (job.insights or [])
        ],
        "reports": [
            {
                "report_type": r.report_type.value if hasattr(r.report_type, "value") else r.report_type,
                "title": r.title,
                "executive_summary": r.executive_summary,
                "structured_content": r.structured_content,
            }
            for r in (job.reports or [])
        ],
    }

    pdf_bytes = generate_report_pdf(job_data)
    filename = f"{job.company_name.lower().replace(' ', '-')}-competitive-intelligence.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
