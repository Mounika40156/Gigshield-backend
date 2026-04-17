"""
MongoDB-backed data store for GigShield.

Collections:
  - users        : registered gig workers (keyed by phone)
  - workers      : seed demo workers for fraud detection panel
  - policies     : active weekly insurance policies (keyed by user_id)
  - claims       : parametric claim history
  - otp          : one-time password store
  - fraud_stats  : aggregate fraud detection counters (single document)

On first startup the 'workers' collection is seeded with 3 demo profiles
and the 'fraud_stats' document is initialised.

Connection string comes from the MONGO_URI environment variable.
  - Docker Compose sets it to  mongodb://mongodb:27017
  - Local dev defaults to      mongodb://localhost:27017
"""

import os
import copy
import logging
import certifi
from pymongo import MongoClient, DESCENDING
from pymongo.errors import PyMongoError
from app.data.mock_data import SEED_WORKERS

logger = logging.getLogger("gigshield.store")

# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------

MONGO_URI = os.getenv("MONGO_URI", "mongodb+srv://2300040156ece_db_user:RCBZoQ9b69430mqk@cluster1.te6hnxh.mongodb.net/?appName=Cluster")
DB_NAME = os.getenv("MONGO_DB", "gigshield")

client: MongoClient = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=3000,
    tlsCAFile=certifi.where()
)
db = client[DB_NAME]

# ---------------------------------------------------------------------------
# Collection references
# ---------------------------------------------------------------------------

users_col = db["users"]
workers_col = db["workers"]
policies_col = db["policies"]
claims_col = db["claims"]
otp_col = db["otp"]
fraud_stats_col = db["fraud_stats"]
admins_col = db["admins"]
settings_col = db["settings"]

# ---------------------------------------------------------------------------
# In-memory fallback (used when MongoDB is unreachable)
# ---------------------------------------------------------------------------

_fallback_users: dict[str, dict] = {}
_fallback_workers: dict[str, dict] = {w["id"]: copy.deepcopy(w) for w in SEED_WORKERS}
_fallback_policies: dict[str, dict] = {}
_fallback_claims: list[dict] = []
_fallback_otp: dict[str, str] = {}
_fallback_fraud_stats: dict = {
    "total_checked": 0,
    "fraud_blocked": 0,
    "fraud_passed": 0,
    "total_premium_collected": 0,
    "total_claims_paid": 0,
}
_fallback_admins: dict[str, dict] = {}
_fallback_settings: dict = {
    "demo_mode": True,
    "auto_approve_claims": False,
    "fraud_threshold": 0.5,
    "max_claims_per_week": 3,
    "otp_code": "1234",
}


def _mongo_available() -> bool:
    """Quick check whether MongoDB is reachable."""
    try:
        client.admin.command("ping")
        return True
    except PyMongoError:
        return False


# ---------------------------------------------------------------------------
# Indexes (idempotent — safe to call every startup)
# ---------------------------------------------------------------------------


def ensure_indexes():
    """Create indexes for fast lookups. Silently skips if Mongo is down."""
    try:
        # Test connection
        client.admin.command("ping")
        logger.info("✓ MongoDB connected successfully to: %s", DB_NAME)

        users_col.create_index("phone", unique=True)
        users_col.create_index("id", unique=True)
        workers_col.create_index("id", unique=True)
        policies_col.create_index("user_id", unique=True)
        claims_col.create_index([("date", DESCENDING)])
        otp_col.create_index("phone", unique=True)
        admins_col.create_index("username", unique=True)
        admins_col.create_index("id", unique=True)
        logger.info("MongoDB indexes created.")
    except PyMongoError as exc:
        logger.warning("MongoDB unavailable — skipping indexes: %s", exc)


# ---------------------------------------------------------------------------
# Seed data (runs once if the workers collection is empty)
# ---------------------------------------------------------------------------


def seed_data():
    """Insert demo workers and initialise fraud_stats if the DB is fresh."""
    try:
        if workers_col.count_documents({}) == 0:
            workers_col.insert_many(copy.deepcopy(SEED_WORKERS))
            logger.info("Seeded %d demo workers.", len(SEED_WORKERS))

        if fraud_stats_col.count_documents({}) == 0:
            fraud_stats_col.insert_one(
                {
                    "_id": "global",
                    "total_checked": 0,
                    "fraud_blocked": 0,
                    "fraud_passed": 0,
                    "total_premium_collected": 0,
                    "total_claims_paid": 0,
                }
            )
            logger.info("Initialised fraud_stats document.")
    except PyMongoError as exc:
        logger.warning("MongoDB unavailable — skipping seed: %s", exc)


# ---------------------------------------------------------------------------
# Helper: strip Mongo's _id before returning to the API layer
# ---------------------------------------------------------------------------


def _clean(doc: dict | None) -> dict | None:
    if doc is None:
        return None
    doc.pop("_id", None)
    return doc


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


def insert_user(user: dict):
    try:
        users_col.replace_one({"phone": user["phone"]}, user, upsert=True)
    except PyMongoError:
        _fallback_users[user["phone"]] = user


def find_user_by_phone(phone: str) -> dict | None:
    try:
        return _clean(users_col.find_one({"phone": phone}))
    except PyMongoError:
        return _fallback_users.get(phone)


def find_user_by_id(user_id: str) -> dict | None:
    try:
        return _clean(users_col.find_one({"id": user_id}))
    except PyMongoError:
        for u in _fallback_users.values():
            if u.get("id") == user_id:
                return u
        return None


# ---------------------------------------------------------------------------
# Workers (demo fraud detection panel)
# ---------------------------------------------------------------------------


def find_all_workers() -> list[dict]:
    try:
        results = [_clean(w) for w in workers_col.find()]
        return results if results else list(_fallback_workers.values())
    except PyMongoError:
        return list(_fallback_workers.values())


def find_worker(worker_id: str) -> dict | None:
    try:
        result = _clean(workers_col.find_one({"id": worker_id}))
        return result if result else _fallback_workers.get(worker_id)
    except PyMongoError:
        return _fallback_workers.get(worker_id)


# ---------------------------------------------------------------------------
# OTP
# ---------------------------------------------------------------------------


def save_otp(phone: str, code: str):
    try:
        otp_col.replace_one(
            {"phone": phone}, {"phone": phone, "code": code}, upsert=True
        )
    except PyMongoError:
        _fallback_otp[phone] = code


def get_otp(phone: str) -> str | None:
    try:
        doc = otp_col.find_one({"phone": phone})
        return doc["code"] if doc else _fallback_otp.get(phone)
    except PyMongoError:
        return _fallback_otp.get(phone)


# ---------------------------------------------------------------------------
# Policies
# ---------------------------------------------------------------------------


def upsert_policy(user_id: str, policy: dict):
    try:
        policy["user_id"] = user_id
        policies_col.replace_one({"user_id": user_id}, policy, upsert=True)
    except PyMongoError:
        _fallback_policies[user_id] = policy


def find_policy(user_id: str) -> dict | None:
    try:
        return _clean(policies_col.find_one({"user_id": user_id}))
    except PyMongoError:
        return _fallback_policies.get(user_id)


# ---------------------------------------------------------------------------
# Claims
# ---------------------------------------------------------------------------


def insert_claim(claim: dict):
    try:
        claims_col.insert_one(claim.copy())
    except PyMongoError:
        _fallback_claims.insert(0, claim)


def find_all_claims() -> list[dict]:
    try:
        results = [_clean(c) for c in claims_col.find().sort("date", DESCENDING)]
        return results if results else _fallback_claims
    except PyMongoError:
        return _fallback_claims


# ---------------------------------------------------------------------------
# Fraud stats (single aggregate document with _id = "global")
# ---------------------------------------------------------------------------


def get_fraud_stats() -> dict:
    try:
        doc = fraud_stats_col.find_one({"_id": "global"})
        if doc:
            doc.pop("_id", None)
            return doc
    except PyMongoError:
        pass
    return dict(_fallback_fraud_stats)


def increment_fraud_stat(field: str, amount: int = 1):
    try:
        fraud_stats_col.update_one(
            {"_id": "global"},
            {"$inc": {field: amount}},
            upsert=True,
        )
    except PyMongoError:
        _fallback_fraud_stats[field] = _fallback_fraud_stats.get(field, 0) + amount


# ---------------------------------------------------------------------------
# Admins
# ---------------------------------------------------------------------------


def insert_admin(admin: dict):
    try:
        admins_col.replace_one({"username": admin["username"]}, admin, upsert=True)
    except PyMongoError:
        _fallback_admins[admin["username"]] = admin


def find_admin_by_username(username: str) -> dict | None:
    try:
        return _clean(admins_col.find_one({"username": username}))
    except PyMongoError:
        return _fallback_admins.get(username)


def find_admin_by_id(admin_id: str) -> dict | None:
    try:
        return _clean(admins_col.find_one({"id": admin_id}))
    except PyMongoError:
        for a in _fallback_admins.values():
            if a.get("id") == admin_id:
                return a
        return None


def find_all_admins() -> list[dict]:
    try:
        results = [_clean(a) for a in admins_col.find()]
        return results if results else list(_fallback_admins.values())
    except PyMongoError:
        return list(_fallback_admins.values())


def delete_admin(admin_id: str) -> bool:
    try:
        result = admins_col.delete_one({"id": admin_id})
        return result.deleted_count > 0
    except PyMongoError:
        for username, admin in list(_fallback_admins.items()):
            if admin.get("id") == admin_id:
                del _fallback_admins[username]
                return True
        return False


# ---------------------------------------------------------------------------
# All Users (for admin listing)
# ---------------------------------------------------------------------------


def find_all_users() -> list[dict]:
    try:
        results = [_clean(u) for u in users_col.find()]
        return results if results else list(_fallback_users.values())
    except PyMongoError:
        return list(_fallback_users.values())


def update_user(user_id: str, updates: dict) -> dict | None:
    try:
        users_col.update_one({"id": user_id}, {"$set": updates})
        return _clean(users_col.find_one({"id": user_id}))
    except PyMongoError:
        for phone, user in _fallback_users.items():
            if user.get("id") == user_id:
                user.update(updates)
                return user
        return None


def delete_user(user_id: str) -> bool:
    try:
        result = users_col.delete_one({"id": user_id})
        # Also clean up related policy
        policies_col.delete_one({"user_id": user_id})
        return result.deleted_count > 0
    except PyMongoError:
        for phone, user in list(_fallback_users.items()):
            if user.get("id") == user_id:
                del _fallback_users[phone]
                _fallback_policies.pop(user_id, None)
                return True
        return False


def count_users() -> int:
    try:
        return users_col.count_documents({})
    except PyMongoError:
        return len(_fallback_users)


# ---------------------------------------------------------------------------
# All Policies (for admin listing)
# ---------------------------------------------------------------------------


def find_all_policies() -> list[dict]:
    try:
        results = [_clean(p) for p in policies_col.find()]
        return results if results else list(_fallback_policies.values())
    except PyMongoError:
        return list(_fallback_policies.values())


def update_policy(user_id: str, updates: dict) -> dict | None:
    try:
        policies_col.update_one({"user_id": user_id}, {"$set": updates})
        return _clean(policies_col.find_one({"user_id": user_id}))
    except PyMongoError:
        policy = _fallback_policies.get(user_id)
        if policy:
            policy.update(updates)
            return policy
        return None


def delete_policy(user_id: str) -> bool:
    try:
        result = policies_col.delete_one({"user_id": user_id})
        return result.deleted_count > 0
    except PyMongoError:
        if user_id in _fallback_policies:
            del _fallback_policies[user_id]
            return True
        return False


def count_policies() -> int:
    try:
        return policies_col.count_documents({})
    except PyMongoError:
        return len(_fallback_policies)


def count_active_policies() -> int:
    try:
        return policies_col.count_documents({"status": "ACTIVE"})
    except PyMongoError:
        return sum(
            1 for p in _fallback_policies.values() if p.get("status") == "ACTIVE"
        )


# ---------------------------------------------------------------------------
# Claims (admin operations)
# ---------------------------------------------------------------------------


def update_claim(claim_id: str, updates: dict) -> dict | None:
    try:
        claims_col.update_one({"id": claim_id}, {"$set": updates})
        return _clean(claims_col.find_one({"id": claim_id}))
    except PyMongoError:
        for claim in _fallback_claims:
            if claim.get("id") == claim_id:
                claim.update(updates)
                return claim
        return None


def delete_claim(claim_id: str) -> bool:
    try:
        result = claims_col.delete_one({"id": claim_id})
        return result.deleted_count > 0
    except PyMongoError:
        for i, claim in enumerate(_fallback_claims):
            if claim.get("id") == claim_id:
                _fallback_claims.pop(i)
                return True
        return False


def count_claims() -> int:
    try:
        return claims_col.count_documents({})
    except PyMongoError:
        return len(_fallback_claims)


def count_claims_by_status(status: str) -> int:
    try:
        return claims_col.count_documents({"status": status})
    except PyMongoError:
        return sum(1 for c in _fallback_claims if c.get("status") == status)


# ---------------------------------------------------------------------------
# Settings (single document with _id = "global")
# ---------------------------------------------------------------------------


def get_settings() -> dict:
    try:
        doc = settings_col.find_one({"_id": "global"})
        if doc:
            doc.pop("_id", None)
            return doc
    except PyMongoError:
        pass
    return dict(_fallback_settings)


def update_settings(updates: dict) -> dict:
    try:
        settings_col.update_one(
            {"_id": "global"},
            {"$set": updates},
            upsert=True,
        )
        doc = settings_col.find_one({"_id": "global"})
        if doc:
            doc.pop("_id", None)
            return doc
    except PyMongoError:
        _fallback_settings.update(updates)
    return dict(_fallback_settings)
