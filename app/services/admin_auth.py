"""
Admin authentication service.

Handles JWT token creation/verification and password hashing
for the admin dashboard. Uses python-jose for JWT and passlib for bcrypt.
"""

import os
import time
import logging
from datetime import datetime, timedelta

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.services import store

logger = logging.getLogger("gigshield.admin_auth")

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SECRET_KEY = os.getenv(
    "ADMIN_JWT_SECRET", "gigshield-admin-secret-key-change-in-production"
)
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ADMIN_TOKEN_EXPIRY_MINUTES", "480")
)  # 8 hours

# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plaintext password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ---------------------------------------------------------------------------
# JWT token management
# ---------------------------------------------------------------------------


def create_access_token(admin_id: str, role: str) -> str:
    """Create a signed JWT access token for an admin user."""
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": admin_id,
        "role": role,
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "admin_access",
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict:
    """Decode and validate a JWT token. Raises on invalid/expired tokens."""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("type") != "admin_access":
            raise JWTError("Invalid token type")
        return payload
    except JWTError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid or expired token: {str(e)}",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ---------------------------------------------------------------------------
# FastAPI dependency — extracts and validates the Bearer token
# ---------------------------------------------------------------------------

security = HTTPBearer()


def get_current_admin(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> dict:
    """
    FastAPI dependency that validates the admin JWT token
    and returns the admin document from the database.
    """
    payload = decode_access_token(credentials.credentials)
    admin_id = payload.get("sub")

    if not admin_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )

    admin = store.find_admin_by_id(admin_id)
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Admin account not found",
        )

    return admin


def require_role(*allowed_roles: str):
    """
    Factory that returns a FastAPI dependency checking that the
    authenticated admin has one of the specified roles.

    Usage:
        @router.get("/sensitive", dependencies=[Depends(require_role("super_admin"))])
    """

    def _role_checker(admin: dict = Depends(get_current_admin)) -> dict:
        if admin.get("role") not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires one of: {', '.join(allowed_roles)}",
            )
        return admin

    return _role_checker


# ---------------------------------------------------------------------------
# Admin account management (business logic)
# ---------------------------------------------------------------------------


def authenticate_admin(username: str, password: str) -> dict | None:
    """Verify admin credentials and return the admin document or None."""
    admin = store.find_admin_by_username(username)
    if not admin:
        return None
    if not verify_password(password, admin.get("password_hash", "")):
        return None
    return admin


def create_admin(username: str, password: str, name: str, role: str = "admin") -> dict:
    """Create a new admin user. Raises if username already exists."""
    existing = store.find_admin_by_username(username)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Admin username '{username}' already exists",
        )

    admin = {
        "id": f"ADM-{int(time.time() * 1000)}",
        "username": username,
        "password_hash": hash_password(password),
        "name": name,
        "role": role,
        "created_at": datetime.utcnow().isoformat(),
    }

    store.insert_admin(admin)
    logger.info("Created admin user: %s (role: %s)", username, role)
    return admin


def seed_default_admin():
    """
    Create the default super_admin account if no admins exist.
    Called during application startup.
    """
    existing = store.find_admin_by_username("admin")
    if existing:
        return

    create_admin(
        username="admin",
        password="admin123",
        name="System Administrator",
        role="super_admin",
    )
    logger.info("Seeded default admin (username: admin, password: admin123)")
