"""
Admin API Router — Protected endpoints for the admin dashboard.

All routes require a valid JWT Bearer token obtained from POST /admin/login.
Role-based access is enforced via the require_role dependency.

Endpoint groups:
  - Auth:       login, profile
  - Users:      list, get, update, delete
  - Policies:   list, get, update, delete
  - Claims:     list, get, update, delete
  - Analytics:  platform-wide metrics
  - Settings:   platform configuration
  - Admins:     manage admin accounts (super_admin only)
"""

import logging
from fastapi import APIRouter, Depends, HTTPException, status

from app.models.schemas import (
    AdminLoginRequest,
    AdminTokenResponse,
    AdminProfileResponse,
    AdminCreateRequest,
    UserUpdateRequest,
    PolicyUpdateRequest,
    ClaimUpdateRequest,
    PlatformAnalytics,
    SystemSettings,
)
from app.services import store
from app.services.admin_auth import (
    authenticate_admin,
    create_access_token,
    create_admin,
    get_current_admin,
    require_role,
)

logger = logging.getLogger("gigshield.admin_api")

router = APIRouter(prefix="/admin", tags=["Admin"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _admin_to_response(admin: dict) -> dict:
    """Strip sensitive fields from admin document before returning."""
    return {
        "id": admin["id"],
        "username": admin["username"],
        "name": admin["name"],
        "role": admin["role"],
        "created_at": admin.get("created_at", ""),
    }


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


@router.post("/login", response_model=AdminTokenResponse)
def admin_login(body: AdminLoginRequest):
    """Authenticate admin and return a JWT access token."""
    admin = authenticate_admin(body.username, body.password)
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    token = create_access_token(admin["id"], admin["role"])

    return {
        "access_token": token,
        "token_type": "bearer",
        "admin": _admin_to_response(admin),
    }


@router.get("/profile", response_model=AdminProfileResponse)
def admin_profile(admin: dict = Depends(get_current_admin)):
    """Get the currently authenticated admin's profile."""
    return _admin_to_response(admin)


# ---------------------------------------------------------------------------
# User Management
# ---------------------------------------------------------------------------


@router.get("/users")
def list_users(admin: dict = Depends(get_current_admin)):
    """List all registered gig workers."""
    users = store.find_all_users()
    return {"users": users, "total": len(users)}


@router.get("/users/{user_id}")
def get_user(user_id: str, admin: dict = Depends(get_current_admin)):
    """Get a single user by ID."""
    user = store.find_user_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Attach their policy if it exists
    policy = store.find_policy(user_id)
    return {"user": user, "policy": policy}


@router.put("/users/{user_id}")
def update_user(
    user_id: str,
    body: UserUpdateRequest,
    admin: dict = Depends(require_role("super_admin", "admin")),
):
    """Update a user's details."""
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    updated = store.update_user(user_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="User not found")

    return {"user": updated, "message": "User updated successfully"}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: str,
    admin: dict = Depends(require_role("super_admin")),
):
    """Delete a user and their associated policy. Super admin only."""
    deleted = store.delete_user(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="User not found")

    return {"message": f"User {user_id} deleted successfully"}


# ---------------------------------------------------------------------------
# Policy Management
# ---------------------------------------------------------------------------


@router.get("/policies")
def list_policies(admin: dict = Depends(get_current_admin)):
    """List all policies with associated user info."""
    policies = store.find_all_policies()

    enriched = []
    for policy in policies:
        user_id = policy.get("user_id", "")
        user = store.find_user_by_id(user_id)
        enriched.append(
            {
                **policy,
                "user_name": user.get("name", "Unknown") if user else "Unknown",
                "user_phone": user.get("phone", "") if user else "",
            }
        )

    return {"policies": enriched, "total": len(enriched)}


@router.put("/policies/{user_id}")
def update_policy(
    user_id: str,
    body: PolicyUpdateRequest,
    admin: dict = Depends(require_role("super_admin", "admin")),
):
    """Update a policy's details."""
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    updated = store.update_policy(user_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Policy not found")

    return {"policy": updated, "message": "Policy updated successfully"}


@router.delete("/policies/{user_id}")
def delete_policy(
    user_id: str,
    admin: dict = Depends(require_role("super_admin", "admin")),
):
    """Delete a policy."""
    deleted = store.delete_policy(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Policy not found")

    return {"message": f"Policy for user {user_id} deleted successfully"}


# ---------------------------------------------------------------------------
# Claims Management
# ---------------------------------------------------------------------------


@router.get("/claims")
def list_claims(admin: dict = Depends(get_current_admin)):
    """List all claims with processing details."""
    claims = store.find_all_claims()
    return {"claims": claims, "total": len(claims)}


@router.put("/claims/{claim_id}")
def update_claim(
    claim_id: str,
    body: ClaimUpdateRequest,
    admin: dict = Depends(require_role("super_admin", "admin")),
):
    """Update a claim's status or fraud reason."""
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=400, detail="No fields to update")

    updated = store.update_claim(claim_id, updates)
    if not updated:
        raise HTTPException(status_code=404, detail="Claim not found")

    return {"claim": updated, "message": "Claim updated successfully"}


@router.delete("/claims/{claim_id}")
def delete_claim(
    claim_id: str,
    admin: dict = Depends(require_role("super_admin")),
):
    """Delete a claim record. Super admin only."""
    deleted = store.delete_claim(claim_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Claim not found")

    return {"message": f"Claim {claim_id} deleted successfully"}


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------


@router.get("/analytics", response_model=PlatformAnalytics)
def get_analytics(admin: dict = Depends(get_current_admin)):
    """Get platform-wide analytics for the admin dashboard."""
    users = store.find_all_users()
    policies = store.find_all_policies()
    claims = store.find_all_claims()
    fraud_stats = store.get_fraud_stats()

    # Aggregate by city
    users_by_city: dict[str, int] = {}
    users_by_platform: dict[str, int] = {}
    risk_distribution: dict[str, int] = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}

    for user in users:
        city = user.get("city", "Unknown")
        users_by_city[city] = users_by_city.get(city, 0) + 1

        platform = user.get("platform", "Unknown")
        users_by_platform[platform] = users_by_platform.get(platform, 0) + 1

        risk_zone = user.get("risk_profile", {}).get("zone", "MEDIUM")
        risk_distribution[risk_zone] = risk_distribution.get(risk_zone, 0) + 1

    # Claims aggregation
    paid_claims = [c for c in claims if c.get("status") == "PAID"]
    blocked_claims = [c for c in claims if c.get("status") == "FRAUD BLOCKED"]
    total_paid = sum(c.get("amount", 0) for c in paid_claims)
    total_premium = fraud_stats.get("total_premium_collected", 0)

    active_policies = sum(1 for p in policies if p.get("status") == "ACTIVE")

    bcr = round(total_paid / total_premium, 2) if total_premium > 0 else 0.0

    return {
        "total_users": len(users),
        "total_policies": len(policies),
        "active_policies": active_policies,
        "total_claims": len(claims),
        "paid_claims": len(paid_claims),
        "blocked_claims": len(blocked_claims),
        "total_premium_collected": total_premium,
        "total_claims_paid": total_paid,
        "bcr": bcr,
        "users_by_city": users_by_city,
        "users_by_platform": users_by_platform,
        "claims_by_status": {
            "PAID": len(paid_claims),
            "FRAUD BLOCKED": len(blocked_claims),
            "PROCESSING": sum(1 for c in claims if c.get("status") == "PROCESSING"),
        },
        "risk_distribution": risk_distribution,
    }


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------


@router.get("/settings", response_model=SystemSettings)
def get_settings(admin: dict = Depends(get_current_admin)):
    """Get platform-wide settings."""
    return store.get_settings()


@router.put("/settings", response_model=SystemSettings)
def update_settings(
    body: SystemSettings,
    admin: dict = Depends(require_role("super_admin")),
):
    """Update platform-wide settings. Super admin only."""
    updates = body.model_dump()
    return store.update_settings(updates)


# ---------------------------------------------------------------------------
# Admin Account Management (super_admin only)
# ---------------------------------------------------------------------------


@router.get("/admins")
def list_admins(admin: dict = Depends(require_role("super_admin"))):
    """List all admin accounts."""
    admins = store.find_all_admins()
    return {
        "admins": [_admin_to_response(a) for a in admins],
        "total": len(admins),
    }


@router.post("/admins", status_code=201)
def create_admin_account(
    body: AdminCreateRequest,
    admin: dict = Depends(require_role("super_admin")),
):
    """Create a new admin account. Super admin only."""
    new_admin = create_admin(
        username=body.username,
        password=body.password,
        name=body.name,
        role=body.role.value,
    )
    return {
        "admin": _admin_to_response(new_admin),
        "message": f"Admin '{body.username}' created successfully",
    }


@router.delete("/admins/{admin_id}")
def delete_admin_account(
    admin_id: str,
    admin: dict = Depends(require_role("super_admin")),
):
    """Delete an admin account. Cannot delete yourself."""
    if admin_id == admin["id"]:
        raise HTTPException(
            status_code=400,
            detail="Cannot delete your own admin account",
        )

    deleted = store.delete_admin(admin_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Admin not found")

    return {"message": f"Admin {admin_id} deleted successfully"}
