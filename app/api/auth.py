"""
Auth API routes: OTP send/verify, registration, and login.
"""

from fastapi import APIRouter, HTTPException

from app.models.schemas import (
    OTPRequest,
    OTPVerifyRequest,
    RegisterRequest,
    LoginRequest,
    UserResponse,
)
from app.services.business import send_otp, verify_otp, register_user, login_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/otp/send", summary="Send OTP to phone number")
def api_send_otp(req: OTPRequest):
    """
    Send a one-time password to the given phone number.
    Demo mode: always sends '1234'.
    """
    result = send_otp(req.phone)
    return result


@router.post("/otp/verify", summary="Verify OTP")
def api_verify_otp(req: OTPVerifyRequest):
    """
    Verify the OTP entered by the user.
    Demo mode: accepts '1234' for any phone number.
    """
    result = verify_otp(req.phone, req.otp)
    if not result.get("verified"):
        raise HTTPException(status_code=400, detail="Invalid OTP. Use 1234 for demo.")
    return result


@router.post(
    "/register", summary="Register new gig worker", response_model=UserResponse
)
def api_register(req: RegisterRequest):
    """
    Full 4-step registration:
      1. Personal info (name, phone, email)
      2. Work details (platform, city, vehicle, earnings)
      3. Verification (OTP + GPS + partner ID) — done client-side
      4. AI Risk Profile — computed here via ML model

    Returns the complete user profile including AI risk assessment.
    """
    user = register_user(req.model_dump())
    return user


@router.post("/login", summary="Login with phone + OTP")
def api_login(req: LoginRequest):
    """
    Login with phone number and OTP.
    Returns the user profile if found, 404 otherwise.
    """
    # Verify OTP first
    otp_result = verify_otp(req.phone, req.otp)
    if not otp_result.get("verified"):
        raise HTTPException(status_code=400, detail="Invalid OTP. Use 1234 for demo.")

    user = login_user(req.phone)
    if not user:
        raise HTTPException(
            status_code=404, detail="No account found for this number. Register first."
        )

    return user
