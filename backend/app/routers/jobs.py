"""
Job management endpoints.

POST   /api/jobs          — create a new research job
GET    /api/jobs          — list jobs for the current user (paginated)
GET    /api/jobs/{id}     — get job detail with all relationships
POST   /api/jobs/{id}/run — trigger the research workflow
PATCH  /api/jobs/{id}     — update job metadata
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.job import JobCreate, JobUpdate, JobResponse, JobListResponse
from app.schemas.company import TargetCompanyResponse, CompetitorResponse
from app.schemas.agent_run import AgentRunResponse
from app.schemas.insight import InsightResponse
from app.services.job_service import JobService

router = APIRouter(prefix="/api/jobs", tags=["jobs"])


@router.post("", response_model=JobResponse, status_code=201)
async def create_job(
    payload: JobCreate,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new research job owned by the current user."""
    service = JobService(db)
    job = await service.create_job(payload, user_id=current_user.id)
    return JobResponse.model_validate(job)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List jobs for the current user, newest first."""
    service = JobService(db)
    jobs, total = await service.list_jobs(page=page, page_size=page_size, user_id=current_user.id)
    return JobListResponse(
        items=[JobResponse.model_validate(j) for j in jobs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a single job by ID (must belong to current user)."""
    service = JobService(db)
    job = await service.get_job(job_id, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse.model_validate(job)


@router.get("/{job_id}/full")
async def get_job_full(
    job_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get a job with all nested data (must belong to current user)."""
    service = JobService(db)
    job = await service.get_job(job_id, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    return {
        "job": JobResponse.model_validate(job),
        "target_company": (
            TargetCompanyResponse.model_validate(job.target_company)
            if job.target_company else None
        ),
        "competitors": [
            CompetitorResponse.model_validate(c) for c in (job.competitors or [])
        ],
        "agent_runs": [
            AgentRunResponse.model_validate(r) for r in (job.agent_runs or [])
        ],
        "insights": [
            InsightResponse.model_validate(i) for i in (job.insights or [])
        ],
        "reports": [
            {
                "id": r.id,
                "report_type": r.report_type,
                "title": r.title,
                "status": r.status,
                "executive_summary": r.executive_summary,
                "structured_content": r.structured_content,
                "error_message": r.error_message,
                "created_at": r.created_at,
            }
            for r in (job.reports or [])
        ],
    }


@router.post("/{job_id}/run", response_model=JobResponse)
async def run_job(
    job_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Trigger the research workflow for a job owned by the current user."""
    service = JobService(db)
    job = await service.run_job(job_id, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse.model_validate(job)


@router.delete("/{job_id}", status_code=204)
async def delete_job(
    job_id: str,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Permanently delete a job and all its related data."""
    service = JobService(db)
    deleted = await service.delete_job(job_id, user_id=current_user.id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Job not found")


@router.patch("/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: str,
    payload: JobUpdate,
    db=Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Partially update a job's metadata (must belong to current user)."""
    service = JobService(db)
    job = await service.update_job(job_id, payload, user_id=current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return JobResponse.model_validate(job)
