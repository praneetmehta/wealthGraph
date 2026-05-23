"""Resolve the user's display currency for read endpoints."""

from typing import Optional

from sqlmodel import Session, select

from app.db.config import settings
from app.models.models import UserProfile
from app.schemas.profile import DEFAULT_DISPLAY_CURRENCIES


def resolve_display_currency(
    session: Session,
    user_id: int,
    query_currency: Optional[str] = None,
) -> str:
    """Prefer explicit query param, then profile preference, then system default."""
    if query_currency:
        code = query_currency.strip().upper()
        if len(code) == 3 and code.isalpha():
            return code

    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == user_id)
    ).first()
    if profile and profile.display_currency:
        return profile.display_currency.upper()

    return settings.DEFAULT_CURRENCY or DEFAULT_DISPLAY_CURRENCIES[0]
