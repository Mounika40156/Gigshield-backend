"""
Policy management API routes.
"""

from fastapi import APIRouter, HTTPException

from app.models.schemas import PolicyActivateRequest, PolicyResponse
from app.services.business import activate_policy, get_policy, renew_policy

router = APIRouter(prefix="/policy", tags=["Policy"])


@router.post(
    "/activate", summary="Activate a new policy", response_model=PolicyResponse
)
def api_activate_policy(req: PolicyActivateRequest):
    """
    Activate or switch to a new weekly insurance policy.
    Runs premium calculation via ML model and creates the policy record.
    """
    result = activate_policy(req.user_id, req.plan)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


@router.get("/{user_id}", summary="Get active policy for a user")
def api_get_policy(user_id: str):
    """Return the currently active policy for the given user ID."""
    policy = get_policy(user_id)
    if not policy:
        raise HTTPException(status_code=404, detail="No active policy found")
    return policy


@router.post("/{user_id}/renew", summary="Renew policy for another week")
def api_renew_policy(user_id: str):
    """Renew the existing policy for another 7-day period."""
    result = renew_policy(user_id)
    if not result:
        raise HTTPException(status_code=404, detail="No policy to renew")
    return result
