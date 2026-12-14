"""Thought pipeline routes: submit, paginate matches, weekly aggregates, and delete."""

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from config import config
from database import MessageTheme, get_async_db
from middleware.rate_limit import make_rate_limit_dependency
from models.thought import (
    PaginatedThoughts,
    ThemeAggregateResponse,
    ThoughtSubmitRequest,
    ThoughtSubmitResult,
)
from routers.submissions import anonymise_submission, require_owner
from services import ai, elastic, embeddings
from services import auth as auth_service
from services.ai import NanoGPTRateLimitError

router = APIRouter(prefix="/thoughts", tags=["thoughts"])

thoughts_rate_limit = make_rate_limit_dependency(
    config.RATE_LIMIT_THOUGHTS_PER_HOUR, 3600, "thoughts", by_account=True
)

_DEMO_AGGREGATES: list[dict] = [
    {"theme": "work_stress", "count": 847, "resolution_count": 186, "resolution_rate": 22},
    {"theme": "general_anxiety", "count": 634, "resolution_count": 120, "resolution_rate": 19},
    {"theme": "loneliness", "count": 521, "resolution_count": 99, "resolution_rate": 19},
    {"theme": "relationship_conflict", "count": 478, "resolution_count": 101, "resolution_rate": 21},
    {"theme": "low_self_esteem", "count": 392, "resolution_count": 94, "resolution_rate": 24},
    {"theme": "grief", "count": 287, "resolution_count": 49, "resolution_rate": 17},
    {"theme": "family_tension", "count": 253, "resolution_count": 56, "resolution_rate": 22},
    {"theme": "burnout", "count": 219, "resolution_count": 39, "resolution_rate": 18},
    {"theme": "self_doubt", "count": 184, "resolution_count": 35, "resolution_rate": 19},
    {"theme": "social_anxiety", "count": 161, "resolution_count": 37, "resolution_rate": 23},
]


@router.post("", response_model=ThoughtSubmitResult)
async def submit_thought(
    request: ThoughtSubmitRequest,
    http_request: Request,
    _: None = Depends(thoughts_rate_limit),
    db: AsyncSession = Depends(get_async_db),
):
    """Run the 3-stage pipeline: local Qwen anonymiser -> NanoGPT rewrite/theme -> MiniLM + Elastic."""
    # Stage 1: Strip PII locally via Ollama; discard raw request.text immediately after.
    anonymised_text = await anonymise_submission(request.text)

    # Stage 2: Rewrite placeholders into natural prose and classify theme in one call.
    try:
        humanised_text, theme_category = await ai.humanize_and_classify(anonymised_text)
    except NanoGPTRateLimitError as err:
        raise HTTPException(
            status_code=429,
            detail="Service is temporarily busy. Please try again in a moment.",
        ) from err
    except Exception as err:
        raise HTTPException(
            status_code=502,
            detail="Humanization service failed. Please try again later.",
        ) from err

    # Stage 3: Embed locally on CPU and record PostgreSQL ownership link (never stored in Elastic).
    message_id = str(uuid.uuid4())
    sentiment_vector = await embeddings.embed(humanised_text)

    authorization = http_request.headers.get("Authorization", "")
    if authorization:
        account_id = auth_service.decode_access_token(authorization.removeprefix("Bearer "))
        if not account_id:
            raise HTTPException(status_code=401, detail="Invalid or expired token.")
        db.add(
            MessageTheme(
                id=str(uuid.uuid4()),
                account_id=account_id,
                message_id=message_id,
                theme_category=theme_category,
            )
        )

    # A failed search must leave no shared entry for a retry to duplicate.
    indexed = False
    try:
        search_result = await elastic.search_similar_thoughts(
            theme_category=theme_category,
            sentiment_vector=sentiment_vector,
            limit=20,
            exclude_message_id=message_id,
        )
        if authorization:
            await db.flush()
        indexed = await elastic.index_thought(
            message_id=message_id,
            humanised_text=humanised_text,
            theme_category=theme_category,
            sentiment_vector=sentiment_vector,
        )
        if not indexed:
            raise RuntimeError("Index unavailable")
        if authorization:
            await db.commit()
    except Exception:
        await db.rollback()
        if indexed:
            await elastic.delete_thought(message_id)
        raise HTTPException(status_code=503, detail="Could not complete submission.") from None

    return ThoughtSubmitResult(
        message_id=message_id,
        anonymised_text=anonymised_text,
        theme_category=theme_category,
        match_count=search_result["total"],
        similar_thoughts=search_result["thoughts"],
        search_after=search_result["search_after"],
    )


@router.get("/similar", response_model=PaginatedThoughts)
async def get_similar_thoughts(
    message_id: str = Query(..., description="Submitted message ID"),
    size: int = Query(20, ge=1, le=100, description="Page size"),
    search_after: str | None = Query(None, description="JSON search_after cursor"),
):
    parsed_cursor: list | None = None
    if search_after is not None:
        try:
            parsed_cursor = json.loads(search_after)
            if not isinstance(parsed_cursor, list):
                raise ValueError
        except (json.JSONDecodeError, ValueError) as err:
            raise HTTPException(
                status_code=422,
                detail="Invalid search_after cursor: must be a JSON array string.",
            ) from err

    try:
        thought_doc = await elastic.get_thought_by_id(message_id)
    except Exception:
        raise HTTPException(status_code=503, detail="Search unavailable.") from None

    if thought_doc is None:
        raise HTTPException(status_code=404, detail="Thought not found.")

    try:
        search_result = await elastic.search_similar_thoughts(
            theme_category=thought_doc["theme_category"],
            sentiment_vector=thought_doc["sentiment_vector"],
            limit=size,
            exclude_message_id=message_id,
            search_after=parsed_cursor,
        )
    except Exception:
        raise HTTPException(status_code=503, detail="Search unavailable.") from None

    return PaginatedThoughts(**search_result)


@router.get("/aggregates", response_model=list[ThemeAggregateResponse])
async def get_theme_aggregates(response: Response):
    """Anonymous weekly theme counts for breathing intensity; labels demo fallback via X-Echo-Demo."""
    response.headers["Cache-Control"] = "public, max-age=3600, stale-while-revalidate=86400"
    aggregates = await elastic.get_aggregates()
    if not aggregates:
        response.headers["X-Echo-Demo"] = "true"
        return _DEMO_AGGREGATES
    return aggregates


@router.delete("/{message_id}")
async def delete_thought(
    message_id: str,
    http_request: Request,
    db: AsyncSession = Depends(get_async_db),
):
    """Verify PostgreSQL ownership before deleting the corresponding Elasticsearch entry."""
    link = await require_owner(http_request, db, message_id)
    if not await elastic.delete_thought(message_id):
        await db.rollback()
        raise HTTPException(status_code=503, detail="Could not delete thought.")
    await db.delete(link)
    await db.commit()
    return {"deleted": True}
