"""Async account deletion route: clears PostgreSQL account and ownership links."""

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import Account, MessageTheme, get_async_db
from services.auth import decode_access_token

router = APIRouter(prefix="/account", tags=["account"])


@router.delete("", response_model=dict)
async def delete_account(
    authorization: str | None = Header(None),
    db: AsyncSession = Depends(get_async_db),
):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing or invalid authorization header")

    user_id = decode_access_token(authorization.removeprefix("Bearer "))
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    account = await db.scalar(select(Account).where(Account.id == user_id))
    if account is None:
        raise HTTPException(status_code=404, detail="Account not found")

    await db.execute(delete(MessageTheme).where(MessageTheme.account_id == user_id))
    await db.delete(account)
    await db.commit()
    return {"deleted": True}
