"""Schemas for 'What helped' peer advice (anonymised locally, stored verbatim)."""

from pydantic import BaseModel, Field, field_validator


class ResolutionSubmit(BaseModel):
    message_id: str = Field(..., min_length=1, max_length=200)
    resolution_text: str = Field(..., min_length=1, max_length=1000)

    @field_validator("resolution_text")
    @classmethod
    def normalise_whitespace(cls, v: str) -> str:
        cleaned = " ".join(v.split())
        if not cleaned:
            raise ValueError("Resolution text must not be blank")
        return cleaned


class ResolutionSubmitResponse(BaseModel):
    success: bool
    message_id: str


class ResolutionResponse(BaseModel):
    message_id: str
    resolution_text: str
