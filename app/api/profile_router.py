from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from datetime import datetime, timezone
from typing import List
from app.db.session import get_session
from app.auth.security import get_current_user
from app.models.models import User, UserProfile
from app.schemas.profile import (
    OnboardingRequest,
    ProfileResponse,
    DisplayCurrencyRequest,
    EraseUserDataRequest,
    EraseUserDataResponse,
    ERASE_USER_DATA_CONFIRMATION_PHRASE,
    DEFAULT_DISPLAY_CURRENCIES,
)
from app.services.user_data_service import erase_all_user_data

router = APIRouter(prefix="/profile", tags=["profile"])


def _normalize_display_currencies(raw: object) -> List[str]:
    if not isinstance(raw, list):
        raise HTTPException(status_code=422, detail="display_currencies must be a list")
    codes: List[str] = []
    for item in raw:
        code = str(item).strip().upper()
        if len(code) != 3 or not code.isalpha():
            raise HTTPException(status_code=422, detail="Each currency must be a 3-letter code")
        if code not in codes:
            codes.append(code)
    if not codes or len(codes) > 3:
        raise HTTPException(status_code=422, detail="Pick between 1 and 3 currencies")
    return codes


def _profile_response(profile: UserProfile | None) -> ProfileResponse:
    if not profile:
        return ProfileResponse(
            onboarding_complete=False,
            preference_vector=None,
            display_currency=DEFAULT_DISPLAY_CURRENCIES[0],
            display_currencies=list(DEFAULT_DISPLAY_CURRENCIES),
        )
    currencies = profile.display_currencies or list(DEFAULT_DISPLAY_CURRENCIES)
    return ProfileResponse(
        onboarding_complete=profile.onboarding_complete,
        preference_vector=profile.preference_vector or None,
        display_currency=profile.display_currency or currencies[0],
        display_currencies=currencies,
    )


@router.get("/me", response_model=ProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Return the current user's profile including onboarding status."""
    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    ).first()
    return _profile_response(profile)


@router.post("/onboarding", response_model=ProfileResponse)
async def save_onboarding(
    request: OnboardingRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Save the completed onboarding preference vector and mark onboarding done."""
    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    ).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        session.add(profile)

    preference_vector = dict(request.preference_vector)
    raw_currencies = preference_vector.get("display_currencies")
    if raw_currencies is not None:
        codes = _normalize_display_currencies(raw_currencies)
        profile.display_currencies = codes
        profile.display_currency = codes[0]

    profile.preference_vector = preference_vector
    profile.onboarding_complete = True
    profile.completed_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(profile)

    return _profile_response(profile)


@router.patch("/display-currency", response_model=ProfileResponse)
async def update_display_currency(
    request: DisplayCurrencyRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """Persist the user's preferred display currency for portfolio totals."""
    code = request.display_currency.strip().upper()
    if len(code) != 3 or not code.isalpha():
        raise HTTPException(status_code=422, detail="display_currency must be a 3-letter code")

    profile = session.exec(
        select(UserProfile).where(UserProfile.user_id == current_user.id)
    ).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        session.add(profile)

    profile.display_currency = code
    session.commit()
    session.refresh(profile)
    return _profile_response(profile)


@router.post("/erase-data", response_model=EraseUserDataResponse)
async def erase_user_data(
    body: EraseUserDataRequest,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    """
    Permanently delete all portfolio data for the authenticated user.

    Requires typing the exact confirmation phrase. The login account is kept.
    """
    if current_user.id is None:
        raise HTTPException(status_code=500, detail="User ID not available")

    if body.confirmation.strip() != ERASE_USER_DATA_CONFIRMATION_PHRASE:
        raise HTTPException(
            status_code=400,
            detail=f'Confirmation must exactly match: {ERASE_USER_DATA_CONFIRMATION_PHRASE}',
        )

    deleted = erase_all_user_data(session, current_user.id)
    return EraseUserDataResponse(
        message="All portfolio data has been erased. Your login account is unchanged.",
        deleted=deleted,
    )
