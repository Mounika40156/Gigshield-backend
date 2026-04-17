"""
Risk assessment and premium calculation API routes.
"""

from fastapi import APIRouter

from app.models.schemas import RiskProfileRequest, PremiumRequest, PremiumResponse
from app.services.business import (
    calculate_risk_profile,
    calculate_premium,
    get_historical_disruptions,
)

router = APIRouter(prefix="/risk", tags=["Risk & Premium"])


@router.post("/assess", summary="Run AI risk assessment")
def api_risk_assess(req: RiskProfileRequest):
    """
    Run the Gradient Boosted Decision Tree model to classify
    a worker into LOW / MEDIUM / HIGH risk zone.

    Uses city weather history, platform risk factor, and earnings level
    as input features.
    """
    profile = calculate_risk_profile(req.city, req.platform, req.daily_earnings)
    return profile


@router.post(
    "/premium", summary="Calculate AI-adjusted premium", response_model=PremiumResponse
)
def api_premium(req: PremiumRequest):
    """
    Calculate the weekly premium using the Linear Regression pricing model.
    Returns full breakdown: premium, risk profile, max payout, expected loss.
    """
    result = calculate_premium(req.plan, req.city, req.platform, req.daily_earnings)
    return result


@router.get("/disruptions/{city}", summary="Historical disruptions for a city")
def api_disruptions(city: str):
    """
    Return 8-month historical disruption data for chart rendering
    in the Premium Calculator page.
    """
    return get_historical_disruptions(city)
