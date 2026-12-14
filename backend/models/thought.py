"""Thought submission, matching, pagination, and weekly aggregate schemas."""

from pydantic import BaseModel, Field, field_validator


class ThoughtSubmitRequest(BaseModel):
    """Raw user thought text (processed in memory only; never logged or persisted)."""

    text: str = Field(..., min_length=1, max_length=1000)

    @field_validator("text")
    @classmethod
    def normalise_whitespace(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if not cleaned:
            raise ValueError("Thought text must not be blank")
        return cleaned


class ThoughtResponse(BaseModel):
    message_id: str
    humanised_text: str
    theme_category: str
    has_resolution: bool
    resolution_text: str | None = None
    similarity_score: float | None = None


class ThoughtSubmitResult(BaseModel):
    message_id: str
    anonymised_text: str
    theme_category: str
    match_count: int
    similar_thoughts: list[ThoughtResponse]
    search_after: list | None = None


class PaginatedThoughts(BaseModel):
    thoughts: list[ThoughtResponse]
    search_after: list | None = None
    total: int


class ThemeAggregateResponse(BaseModel):
    theme: str
    count: int
    resolution_count: int
    resolution_rate: int
