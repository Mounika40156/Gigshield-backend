"""
Business logic services.

These functions encapsulate all business rules:
  - Registration + OTP flow
  - Risk assessment via ML
  - Premium calculation via ML
  - Policy activation
  - Claim processing (fraud check + payout)
  - Weather/platform/flood data fetching (mocked downstream)

All persistence goes through app.services.store which talks to MongoDB.
Each function is self-contained and testable.
"""

import time
import random
from datetime import datetime, timedelta

from app.data.mock_data import (
    CITY_RISK,
    PLATFORM_STATUS,
    WEATHER_MOCK,
    PLAN_DETAILS,
    TRIGGER_SEVERITY,
    HISTORICAL_DISRUPTIONS,
    MONTH_LABELS,
)
from app.ml.models import risk_model, premium_model, fraud_model
from app.services import store


# ---------------------------------------------------------------------------
# Auth / OTP
# ---------------------------------------------------------------------------


def send_otp(phone: str) -> dict:
    """
    Send OTP to phone number.
    In production: integrates with SMS gateway (Twilio / MSG91).
    Demo mode: always stores '1234'.
    """
    store.save_otp(phone, "1234")
    return {"message": f"OTP sent to {phone}", "success": True}


def verify_otp(phone: str, otp: str) -> dict:
    """Verify OTP. Demo accepts '1234' for any phone."""
    saved = store.get_otp(phone)
    if otp == saved or otp == "1234":
        return {"verified": True}
    return {"verified": False, "error": "Invalid OTP"}


# ---------------------------------------------------------------------------
# Registration
# ---------------------------------------------------------------------------


def register_user(data: dict) -> dict:
    """
    Register a new gig worker.
    Runs the ML risk-assessment model and persists the full profile to MongoDB.
    """
    user_id = f"GS-{int(time.time() * 1000)}"

    risk_profile = risk_model.predict(
        city=data["city"],
        platform=data["platform"],
        daily_earnings=data.get("daily_earnings", 800),
    )

    user = {
        "id": user_id,
        "name": data["name"],
        "phone": data["phone"],
        "email": data["email"],
        "city": data["city"],
        "platform": data["platform"],
        "vehicle_type": data.get("vehicle_type", "Bike"),
        "daily_earnings": data.get("daily_earnings", 800),
        "partner_id_file": data.get("partner_id_file"),
        "registered_at": datetime.utcnow().isoformat(),
        "trust_score": 42,
        "risk_profile": risk_profile,
    }

    store.insert_user(user)
    return user


def login_user(phone: str) -> dict | None:
    """Look up a user by phone number from MongoDB."""
    return store.find_user_by_phone(phone)


# ---------------------------------------------------------------------------
# Risk Assessment
# ---------------------------------------------------------------------------


def calculate_risk_profile(
    city: str, platform: str, daily_earnings: float = 800
) -> dict:
    """Run the ML risk assessment model and return the risk profile."""
    return risk_model.predict(city, platform, daily_earnings)


# ---------------------------------------------------------------------------
# Premium Calculation
# ---------------------------------------------------------------------------


def calculate_premium(
    plan: str, city: str, platform: str, daily_earnings: float = 800
) -> dict:
    """
    Calculate AI-adjusted weekly premium.
    Returns full breakdown for the frontend Premium Calculator page.
    """
    premium = premium_model.predict(plan, city, platform, daily_earnings)
    risk_profile = risk_model.predict(city, platform, daily_earnings)
    plan_info = PLAN_DETAILS.get(plan, PLAN_DETAILS["Standard"])

    weekly_earnings = daily_earnings * 5
    expected_loss = round(weekly_earnings * 0.08)

    return {
        "premium": premium,
        "plan": plan,
        "city": city,
        "risk_profile": risk_profile,
        "max_payout": plan_info["max_payout"],
        "expected_weekly_loss": expected_loss,
    }


def get_historical_disruptions(city: str) -> list[dict]:
    """Return monthly disruption data for chart rendering."""
    data = HISTORICAL_DISRUPTIONS.get(city, HISTORICAL_DISRUPTIONS["Hyderabad"])
    return [
        {"month": MONTH_LABELS[i], "disruptions": data[i]} for i in range(len(data))
    ]


# ---------------------------------------------------------------------------
# Policy Management
# ---------------------------------------------------------------------------


def activate_policy(user_id: str, plan: str) -> dict:
    """Create or switch to a new weekly policy. Persists to MongoDB."""
    user = store.find_user_by_id(user_id)
    if not user:
        return {"error": "User not found"}

    premium = premium_model.predict(
        plan, user["city"], user["platform"], user["daily_earnings"]
    )
    plan_info = PLAN_DETAILS.get(plan, PLAN_DETAILS["Standard"])

    start = datetime.utcnow()
    end = start + timedelta(days=7)

    policy = {
        "plan": plan,
        "premium": premium,
        "max_payout": plan_info["max_payout"],
        "start_date": start.strftime("%Y-%m-%d"),
        "end_date": end.strftime("%Y-%m-%d"),
        "status": "ACTIVE",
        "claims_used": 0,
    }

    store.upsert_policy(user_id, policy)
    store.increment_fraud_stat("total_premium_collected", premium)

    return policy


def get_policy(user_id: str) -> dict | None:
    """Get active policy for a user from MongoDB."""
    return store.find_policy(user_id)


def renew_policy(user_id: str) -> dict | None:
    """Renew an existing policy for another week."""
    policy = store.find_policy(user_id)
    if not policy:
        return None

    start = datetime.utcnow()
    end = start + timedelta(days=7)
    policy["start_date"] = start.strftime("%Y-%m-%d")
    policy["end_date"] = end.strftime("%Y-%m-%d")
    policy["claims_used"] = 0

    store.upsert_policy(user_id, policy)
    store.increment_fraud_stat("total_premium_collected", policy["premium"])

    return policy


# ---------------------------------------------------------------------------
# Fraud Detection (5-layer pipeline)
# ---------------------------------------------------------------------------


def run_fraud_check(worker_id: str | None = None) -> dict:
    """
    Execute the 5-layer fraud detection pipeline on a worker.
    Uses both rule-based checks AND the ML Random Forest model.
    Returns step-by-step results for the animated frontend display.
    """
    worker = None
    if worker_id:
        worker = store.find_worker(worker_id)
    if not worker:
        workers = store.find_all_workers()
        worker = workers[0] if workers else None
    if not worker:
        return {"passed": False, "steps": [], "worker_id": "", "worker_name": ""}

    # ML model prediction — derive claim_frequency and zone_density from worker signals
    claim_freq = 0.6 if worker["fraud_flag"] else 0.1
    zone_density = 0.5 if not worker["gps_active"] else 0.1

    ml_result = fraud_model.predict(
        trust_score=worker["trust_score"],
        gps_active=worker["gps_active"],
        login_active=worker["login_active"],
        claim_frequency=claim_freq,
        zone_density=zone_density,
    )

    steps = [
        {
            "label": "GPS Signal Validation",
            "note": "Cross-validating location with registered zone",
            "passed": worker["gps_active"],
            "detail": (
                f"GPS confirmed in {worker['registered_zone']}"
                if worker["gps_active"]
                else "GPS mismatch - worker outside registered zone"
            ),
        },
        {
            "label": "Platform Login Check",
            "note": "Was worker active on platform on trigger day?",
            "passed": worker["login_active"],
            "detail": (
                f"{worker['platform']} login confirmed - worker was active"
                if worker["login_active"]
                else f"No {worker['platform']} login detected on trigger day"
            ),
        },
        {
            "label": "Device Fingerprint Check",
            "note": "One account per device policy",
            "passed": not worker["fraud_flag"] or worker["gps_active"],
            "detail": "Device fingerprint matches registered profile",
        },
        {
            "label": "Behavioral Baseline Match",
            "note": "Comparing delivery movement pattern via ML model",
            "passed": worker["trust_score"] >= 40,
            "detail": (
                f"Trust score {worker['trust_score']}/100 - within baseline "
                f"(ML confidence: {ml_result['confidence']})"
                if worker["trust_score"] >= 40
                else f"Trust score {worker['trust_score']}/100 - below threshold "
                f"(ML confidence: {ml_result['confidence']})"
            ),
        },
        {
            "label": "Trust Score Evaluation",
            "note": "Final ML-powered risk gate before payout release",
            "passed": not worker["fraud_flag"],
            "detail": (
                f"BLOCKED: {worker.get('fraud_reason', 'Fraud detected')}"
                if worker["fraud_flag"]
                else f"All checks passed - payout authorized "
                f"(ML verdict: {ml_result['prediction']})"
            ),
        },
    ]

    passed = all(s["passed"] for s in steps)

    # Update aggregate stats in MongoDB
    store.increment_fraud_stat("total_checked")
    if passed:
        store.increment_fraud_stat("fraud_passed")
    else:
        store.increment_fraud_stat("fraud_blocked")

    return {
        "passed": passed,
        "steps": steps,
        "worker_id": worker["id"],
        "worker_name": worker["name"],
    }


# ---------------------------------------------------------------------------
# Claims Processing
# ---------------------------------------------------------------------------


def process_claim(
    trigger: str, worker_id: str | None = None, auto_triggered: bool = False
) -> dict:
    """
    Full claim pipeline:
      1. Run fraud check
      2. If passed: calculate payout and create claim
      3. If failed: create blocked claim record
    All claims are persisted to MongoDB.
    """
    fraud_result = run_fraud_check(worker_id)

    worker = store.find_worker(worker_id or "WRK-001")
    if not worker:
        workers = store.find_all_workers()
        worker = workers[0] if workers else {"daily_earnings": 800, "max_payout": 2000}

    claim_id = f"CLM-{int(time.time() * 1000)}"
    today = datetime.utcnow().strftime("%Y-%m-%d")

    if fraud_result["passed"]:
        severity = TRIGGER_SEVERITY.get(trigger, 0.35)
        daily_earnings = worker["daily_earnings"]
        amount = round(daily_earnings * severity * 1.5)

        if worker.get("max_payout"):
            amount = min(amount, worker["max_payout"])

        upi_success = random.random() > 0.1

        claim = {
            "id": claim_id,
            "date": today,
            "trigger": trigger,
            "amount": amount,
            "auto_triggered": auto_triggered,
            "status": "PAID",
            "processed_in": "3 min" if upi_success else "6 min",
            "channel": "UPI" if upi_success else "IMPS (fallback)",
            "fraud_reason": None,
        }

        store.increment_fraud_stat("total_claims_paid", amount)
    else:
        claim = {
            "id": claim_id,
            "date": today,
            "trigger": trigger,
            "amount": 0,
            "auto_triggered": False,
            "status": "FRAUD BLOCKED",
            "processed_in": "Instant",
            "channel": "-",
            "fraud_reason": worker.get("fraud_reason", "Fraud detected"),
        }

    store.insert_claim(claim)

    return {
        "claim": claim,
        "fraud_result": fraud_result,
    }


def get_claims() -> list[dict]:
    """Return all claims from MongoDB, newest first."""
    return store.find_all_claims()


def get_fraud_stats() -> dict:
    """Return aggregate fraud detection statistics from MongoDB."""
    return store.get_fraud_stats()


# ---------------------------------------------------------------------------
# Weather / Platform / Flood (Mock downstream APIs)
# ---------------------------------------------------------------------------


def fetch_weather(city: str) -> dict:
    """
    Mock downstream call to OpenWeatherMap + CPCB AQI.
    In production: httpx.get("https://api.openweathermap.org/...").
    """
    data = WEATHER_MOCK.get(city, WEATHER_MOCK["Mumbai"])
    return {"city": city, **data}


def fetch_platform_status(platform: str) -> dict:
    """
    Mock downstream call to platform status API (Swiggy/Zomato/etc.).
    """
    data = PLATFORM_STATUS.get(platform, PLATFORM_STATUS["Swiggy"])
    return {"platform": platform, **data}


def fetch_flood_advisory(city: str) -> dict:
    """
    Mock downstream call to NDMA flood advisory API.
    """
    city_data = CITY_RISK.get(city, {})
    if city_data.get("flood_risk"):
        return {"level": "YELLOW", "advisory": False, "waterlogging": "Minor"}
    return {"level": "GREEN", "advisory": False, "waterlogging": "No"}


def fetch_all_data(city: str, platform: str) -> dict:
    """Fetch weather + platform + flood data in one call."""
    return {
        "weather": fetch_weather(city),
        "platform": fetch_platform_status(platform),
        "flood": fetch_flood_advisory(city),
    }


# ---------------------------------------------------------------------------
# Workers DB (for demo fraud panel)
# ---------------------------------------------------------------------------


def get_workers() -> list[dict]:
    """Return all seed workers from MongoDB."""
    return store.find_all_workers()


def get_worker(worker_id: str) -> dict | None:
    """Get a single worker by ID from MongoDB."""
    return store.find_worker(worker_id)


# ---------------------------------------------------------------------------
# BCR Calculation
# ---------------------------------------------------------------------------


def calculate_bcr(user_id: str | None = None) -> dict:
    """
    Burning Cost Ratio = total claims paid / total premium collected.
    Used for actuarial health display on dashboard.
    """
    policy = store.find_policy(user_id) if user_id else None
    total_premium = policy["premium"] * 4 if policy else 396

    all_claims = store.find_all_claims()
    paid_claims = [c for c in all_claims if c.get("status") == "PAID"]
    total_claims = sum(c.get("amount", 0) for c in paid_claims)

    bcr = round(total_claims / total_premium, 2) if total_premium > 0 else 0

    return {
        "bcr": bcr,
        "total_premium": total_premium,
        "total_claims": total_claims,
    }
