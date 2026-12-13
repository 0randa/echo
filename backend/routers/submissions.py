"""Shared privacy and ownership checks for thought and advice routes."""

from fastapi import HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database import MessageTheme
from services import anonymiser as anonymiser_service
from services.auth import decode_access_token


async def require_owner(request: Request, db: AsyncSession, message_id: str) -> MessageTheme:
    authorization = request.headers.get("Authorization", "")
    account_id = decode_access_token(authorization[7:]) if authorization.startswith("Bearer ") else None
    if not account_id:
        raise HTTPException(status_code=401, detail="Authentication required.")
    link = await db.scalar(select(MessageTheme).where(
        MessageTheme.account_id == account_id, MessageTheme.message_id == message_id
    ).with_for_update())
    if link is None:
        raise HTTPException(status_code=404, detail="Thought not found.")
    return link


async def anonymise_submission(text: str) -> str:
    try:
        return await anonymiser_service.anonymize_text(text)
    except anonymiser_service.OllamaConnectionError as err:
        raise HTTPException(
            status_code=503,
            detail="Anonymization service unavailable. Please try again later.",
        ) from err
    except anonymiser_service.OllamaTimeoutError as err:
        raise HTTPException(
            status_code=503,
            detail="Anonymization service timed out. Please try again later.",
        ) from err
    except anonymiser_service.OllamaResponseError as err:
        raise HTTPException(
            status_code=502,
            detail="Anonymization service returned an invalid response.",
        ) from err
