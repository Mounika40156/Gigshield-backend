"""
Claims processing and fraud detection API routes.
"""

from fastapi import APIRouter

from app.models.schemas import ClaimRequest, FraudCheckRequest
from app.services.business import (
    process_claim,
    get_claims,
    run_fraud_check,
    get_fraud_stats,
    calculate_bcr,
    get_workers,
    get_worker,
)

router = APIRouter(prefix="/claims", tags=["Claims & Fraud"])


@router.post("/process", summary="Process a parametric claim")
def api_process_claim(req: ClaimRequest):
    """
    Full claim pipeline:
      1. Identify the worker
      2. Run 5-layer fraud detection (rule-based + ML Random Forest)
      3. If approved: calculate payout using severity formula
      4. If rejected: create FRAUD BLOCKED record

    Returns both the claim record and the fraud check results
    (step-by-step for frontend animation).
    """
    result = process_claim(
        trigger=req.trigger,
        worker_id=req.worker_id,
        auto_triggered=req.auto_triggered,
    )
    return result


@router.get("/history", summary="Get all claims history")
def api_claims_history():
    """Return all claims in reverse chronological order."""
    return get_claims()


@router.post("/fraud-check", summary="Run fraud check without creating a claim")
def api_fraud_check(req: FraudCheckRequest):
    """
    Run the 5-layer fraud detection pipeline on a specific worker
    without actually processing a claim. Useful for demo/preview.
    """
    result = run_fraud_check(req.worker_id)
    return result


@router.get("/fraud-stats", summary="Get aggregate fraud statistics")
def api_fraud_stats():
    """Return aggregate fraud detection statistics for dashboard."""
    return get_fraud_stats()


@router.get("/bcr", summary="Calculate Burning Cost Ratio")
def api_bcr(user_id: str | None = None):
    """
    Burning Cost Ratio = total claims paid / total premium collected.
    Target zone: 0.55 - 0.70.
    """
    return calculate_bcr(user_id)


# ---------------------------------------------------------------------------
# Workers DB (for demo fraud panel on dashboard)
# ---------------------------------------------------------------------------


@router.get("/workers", summary="Get all demo workers")
def api_get_workers():
    """Return all seed workers for the fraud detection demo table."""
    return get_workers()


@router.get("/workers/{worker_id}", summary="Get a specific worker")
def api_get_worker(worker_id: str):
    """Return a single worker profile by ID."""
    worker = get_worker(worker_id)
    if not worker:
        return {"error": "Worker not found"}
    return worker
