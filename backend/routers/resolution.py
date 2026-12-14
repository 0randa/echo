"""'What helped' peer advice routes: local anonymisation only, stored and shown verbatim."""

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from config import config
from database import get_async_db
from middleware.rate_limit import make_rate_limit_dependency
from models.resolution import ResolutionResponse, ResolutionSubmit, ResolutionSubmitResponse
from routers.submissions import anonymise_submission, require_owner
from services import elastic

router = APIRouter(prefix="/resolution", tags=["resolution"])

resolution_rate_limit = make_rate_limit_dependency(
    config.RATE_LIMIT_RESOLUTION_PER_HOUR, 3600, "resolution", by_account=True
)


@router.post("", response_model=ResolutionSubmitResponse)
async def submit_resolution(
    submission: ResolutionSubmit,
    request: Request,
    _: None = Depends(resolution_rate_limit),
    db: AsyncSession = Depends(get_async_db),
):
    """Verify ownership, anonymise advice locally, and store verbatim (skipping NanoGPT)."""
    # Check ownership first so callers who fail auth never trigger the local model.
    await require_owner(request, db, submission.message_id)
    anonymised_text = await anonymise_submission(submission.resolution_text)

    if not await elastic.store_resolution(
        message_id=submission.message_id,
        resolution_text=anonymised_text,
    ):
        raise HTTPException(
            status_code=502,
            detail="Failed to store resolution. Please try again later.",
        )

    return {"success": True, "message_id": submission.message_id}


@router.get("/{message_id}", response_model=ResolutionResponse)
async def get_resolution(message_id: str):
    resolution = await elastic.get_resolution(message_id)
    if resolution is None:
        raise HTTPException(status_code=404, detail="Resolution not found.")
    return {
        "message_id": resolution["message_id"],
        "resolution_text": resolution["anonymised_text"],
    }
