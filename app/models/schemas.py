"""
Pydantic schemas for all request/response models used across GigShield API.
Each class maps directly to a frontend data structure.
"""

from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class RiskZone(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


class PlanTier(str, Enum):
    Basic = "Basic"
    Standard = "Standard"
    Premium = "Premium"


class ClaimStatus(str, Enum):
    PROCESSING = "PROCESSING"
    PAID = "PAID"
    FRAUD_BLOCKED = "FRAUD BLOCKED"


# ---------------------------------------------------------------------------
# Auth / Registration
# ---------------------------------------------------------------------------


class OTPRequest(BaseModel):
    """Phone number to which OTP should be sent."""

    phone: str = Field(..., min_length=10, max_length=15, examples=["9876543210"])


class OTPVerifyRequest(BaseModel):
    """Phone + OTP for verification."""

    phone: str
    otp: str = Field(..., min_length=4, max_length=4)


class RegisterRequest(BaseModel):
    """Full registration payload from the 4-step onboarding flow."""

    name: str
    phone: str
    email: str
    platform: str  # Swiggy, Zomato, Zepto, Blinkit, Amazon Flex, Flipkart
    city: str  # Mumbai, Delhi, Hyderabad, etc.
    vehicle_type: str = "Bike"
    daily_earnings: float = 800.0
    partner_id_file: Optional[str] = None  # filename of uploaded partner ID


class LoginRequest(BaseModel):
    """Login with phone + OTP."""

    phone: str
    otp: str


# ---------------------------------------------------------------------------
# Risk Profile
# ---------------------------------------------------------------------------


class RiskProfile(BaseModel):
    """AI-generated risk profile for a worker."""

    zone: RiskZone
    score: int = Field(..., ge=0, le=100)
    multiplier: float
    flood_risk: bool = False


class RiskProfileRequest(BaseModel):
    """Input for risk assessment."""

    city: str
    platform: str
    daily_earnings: float = 800.0


# ---------------------------------------------------------------------------
# Premium
# ---------------------------------------------------------------------------


class PremiumRequest(BaseModel):
    """Input for premium calculation."""

    plan: PlanTier
    city: str
    platform: str
    daily_earnings: float = 800.0


class PremiumResponse(BaseModel):
    """Calculated premium with breakdown."""

    premium: int
    plan: PlanTier
    city: str
    risk_profile: RiskProfile
    max_payout: int
    expected_weekly_loss: int


# ---------------------------------------------------------------------------
# Policy
# ---------------------------------------------------------------------------


class PolicyActivateRequest(BaseModel):
    """Activate a new policy."""

    user_id: str
    plan: PlanTier


class PolicyResponse(BaseModel):
    """Active policy details."""

    plan: str
    premium: int
    max_payout: int
    start_date: str
    end_date: str
    status: str = "ACTIVE"
    claims_used: int = 0


# ---------------------------------------------------------------------------
# Worker
# ---------------------------------------------------------------------------


class WorkerProfile(BaseModel):
    """A registered gig worker with fraud-detection fields."""

    id: str
    name: str
    phone: str
    city: str
    platform: str
    registered_zone: str
    daily_earnings: float
    trust_score: int
    gps_active: bool
    login_active: bool
    fraud_flag: bool
    fraud_reason: Optional[str] = None
    risk_profile: RiskProfile
    plan: Optional[str] = None
    premium: Optional[int] = None
    max_payout: Optional[int] = None


class UserResponse(BaseModel):
    """User data returned after registration/login."""

    id: str
    name: str
    phone: str
    email: str
    city: str
    platform: str
    vehicle_type: str
    daily_earnings: float
    registered_at: str
    trust_score: int
    risk_profile: RiskProfile


# ---------------------------------------------------------------------------
# Fraud Detection
# ---------------------------------------------------------------------------


class FraudCheckRequest(BaseModel):
    """Request to run fraud check on a worker."""

    worker_id: Optional[str] = None  # if None, uses logged-in user


class FraudStep(BaseModel):
    """One step in the 5-layer fraud detection pipeline."""

    label: str
    note: str
    passed: bool
    detail: str


class FraudCheckResponse(BaseModel):
    """Result of a 5-layer fraud check."""

    passed: bool
    steps: list[FraudStep]
    worker_id: str
    worker_name: str


# ---------------------------------------------------------------------------
# Claims
# ---------------------------------------------------------------------------


class ClaimRequest(BaseModel):
    """Submit a claim triggered by a parametric event."""

    trigger: str  # e.g. "Heavy Rain (78mm)"
    worker_id: Optional[str] = None
    auto_triggered: bool = False


class ClaimResponse(BaseModel):
    """Claim result after fraud check + payout calculation."""

    id: str
    date: str
    trigger: str
    amount: int
    auto_triggered: bool
    status: ClaimStatus
    processed_in: Optional[str] = None
    channel: str = "UPI"
    fraud_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Weather & External Data
# ---------------------------------------------------------------------------


class WeatherData(BaseModel):
    """Current weather for a city."""

    city: str
    temp: float
    rain: float
    aqi: int
    description: str
    icon: str


class PlatformStatus(BaseModel):
    """Delivery platform uptime status."""

    platform: str
    uptime: float
    last_outage: str
    outage_hours: float
    outage_active: bool


class FloodAdvisory(BaseModel):
    """NDMA flood advisory mock."""

    level: str
    advisory: bool
    waterlogging: str


class AllDataResponse(BaseModel):
    """Combined weather + platform + flood data for dashboard."""

    weather: WeatherData
    platform: PlatformStatus
    flood: FloodAdvisory


# ---------------------------------------------------------------------------
# Dashboard / Stats
# ---------------------------------------------------------------------------


class FraudStats(BaseModel):
    """Aggregate fraud detection statistics."""

    total_checked: int = 0
    fraud_blocked: int = 0
    fraud_passed: int = 0
    total_premium_collected: int = 0
    total_claims_paid: int = 0


class BCRResponse(BaseModel):
    """Burning Cost Ratio for actuarial health."""

    bcr: float
    total_premium: int
    total_claims: int


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------


class AdminRole(str, Enum):
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    VIEWER = "viewer"


class AdminLoginRequest(BaseModel):
    """Admin login credentials."""

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=4)


class AdminTokenResponse(BaseModel):
    """JWT token returned after successful admin login."""

    access_token: str
    token_type: str = "bearer"
    admin: "AdminProfileResponse"


class AdminProfileResponse(BaseModel):
    """Admin profile data (excludes password hash)."""

    id: str
    username: str
    name: str
    role: AdminRole
    created_at: str


class AdminCreateRequest(BaseModel):
    """Create a new admin user."""

    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6)
    name: str
    role: AdminRole = AdminRole.ADMIN


class UserUpdateRequest(BaseModel):
    """Admin request to update a user's details."""

    name: Optional[str] = None
    email: Optional[str] = None
    city: Optional[str] = None
    platform: Optional[str] = None
    vehicle_type: Optional[str] = None
    daily_earnings: Optional[float] = None
    trust_score: Optional[int] = None


class PolicyUpdateRequest(BaseModel):
    """Admin request to update a policy."""

    plan: Optional[str] = None
    status: Optional[str] = None
    max_payout: Optional[int] = None


class ClaimUpdateRequest(BaseModel):
    """Admin request to update a claim status."""

    status: Optional[str] = None
    fraud_reason: Optional[str] = None


class PlatformAnalytics(BaseModel):
    """Aggregate analytics for the admin dashboard."""

    total_users: int = 0
    total_policies: int = 0
    active_policies: int = 0
    total_claims: int = 0
    paid_claims: int = 0
    blocked_claims: int = 0
    total_premium_collected: int = 0
    total_claims_paid: int = 0
    bcr: float = 0.0
    users_by_city: dict = {}
    users_by_platform: dict = {}
    claims_by_status: dict = {}
    risk_distribution: dict = {}


class SystemSettings(BaseModel):
    """Platform-wide settings managed by admin."""

    demo_mode: bool = True
    auto_approve_claims: bool = False
    fraud_threshold: float = 0.5
    max_claims_per_week: int = 3
    otp_code: str = "1234"
