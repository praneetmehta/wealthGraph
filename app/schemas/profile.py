from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List

DEFAULT_DISPLAY_CURRENCIES = ["EUR", "INR", "USD"]
ERASE_USER_DATA_CONFIRMATION_PHRASE = "ERASE ALL MY DATA"


class OnboardingRequest(BaseModel):
    """Payload sent by the frontend when completing onboarding."""
    preference_vector: Dict[str, Any]


class DisplayCurrencyRequest(BaseModel):
    display_currency: str = Field(..., min_length=3, max_length=3)


class ProfileResponse(BaseModel):
    """Returned by GET /profile/me and POST /profile/onboarding."""
    onboarding_complete: bool
    preference_vector: Optional[Dict[str, Any]] = None
    display_currency: str = "EUR"
    display_currencies: List[str] = Field(default_factory=lambda: list(DEFAULT_DISPLAY_CURRENCIES))


class EraseUserDataRequest(BaseModel):
    """Confirm destructive wipe of all portfolio data for the logged-in user."""

    confirmation: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description=f'Type "{ERASE_USER_DATA_CONFIRMATION_PHRASE}" to confirm',
    )


class EraseUserDataResponse(BaseModel):
    """Summary of rows removed during a full data wipe."""

    message: str
    deleted: Dict[str, int]
