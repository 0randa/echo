"""
Resolution router: POST /resolution, GET /resolution/{message_id}

Handles "what helped" advice flow when users resolve issues.

PRIVACY CRITICAL:
- Resolution text goes through Qwen3.5-0.8B anonymiser (same as thoughts)
- Stored verbatim after anonymization (NEVER paraphrased by AI)
- Misconstrued mental health advice is a real harm — we show verbatim only
"""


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
    submission: ResolutionSubmit, request: Request,
    _: None = Depends(resolution_rate_limit), db: AsyncSession = Depends(get_async_db),
):
    """
    Submit "what helped" advice for a resolved thought.

    Flow:
    1. Receive resolution_text (may contain PII)
    2. Anonymize with local Qwen (strip PII, preserve specificity)
    3. Store verbatim in Elasticsearch linked to message_id
    4. Return confirmation with the message ID

    PRIVACY: Raw resolution_text is anonymized immediately and never persisted.
    Anonymized version is stored verbatim and shown verbatim (NOT paraphrased).
    """
    anonymized_text = await anonymise_submission(submission.resolution_text)
    await require_owner(request, db, submission.message_id)

    # Step 2: Store anonymized resolution text in Elasticsearch
    stored = await elastic.store_resolution(
        message_id=submission.message_id,
        resolution_text=anonymized_text,
    )

    if not stored:
        raise HTTPException(
            status_code=502,
            detail="Failed to store resolution. Please try again later.",
        )

    return {"success": True, "message_id": submission.message_id}


@router.get("/{message_id}", response_model=ResolutionResponse)
async def get_resolution(message_id: str):
    """
    Retrieve "what helped" advice for a specific thought.

    Returns anonymized resolution text verbatim, or 404 if no resolution exists.

    PRIVACY: Returns only anonymized resolution text, no user identifiers.
    """
    resolution = await elastic.get_resolution(message_id)

    if resolution is None:
        raise HTTPException(
            status_code=404,
            detail=f"No resolution found for thought {message_id}.",
        )

    return {
        "message_id": resolution["message_id"],
        "resolution_text": resolution["anonymised_text"],
    }
