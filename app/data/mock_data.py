"""
Static mock data for cities, platforms, weather, and seed workers.
This mirrors the FAKE_WORKERS_DB and constants from the original frontend
AppContext.jsx, now served from the backend.
"""

# ---------------------------------------------------------------------------
# City risk profiles (used by ML risk model)
# ---------------------------------------------------------------------------

CITY_RISK = {
    "Mumbai": {"risk_multiplier": 1.4, "zone": "HIGH", "flood_risk": True},
    "Delhi": {"risk_multiplier": 1.3, "zone": "HIGH", "flood_risk": False},
    "Hyderabad": {"risk_multiplier": 1.1, "zone": "MEDIUM", "flood_risk": False},
    "Bengaluru": {"risk_multiplier": 1.2, "zone": "MEDIUM", "flood_risk": True},
    "Chennai": {"risk_multiplier": 1.3, "zone": "HIGH", "flood_risk": True},
    "Kolkata": {"risk_multiplier": 1.4, "zone": "HIGH", "flood_risk": True},
    "Pune": {"risk_multiplier": 1.1, "zone": "MEDIUM", "flood_risk": False},
    "Ahmedabad": {"risk_multiplier": 1.0, "zone": "LOW", "flood_risk": False},
}

# ---------------------------------------------------------------------------
# Platform risk factors & live status (mock Swiggy/Zomato downstream)
# ---------------------------------------------------------------------------

PLATFORM_RISK_FACTORS = {
    "Swiggy": 1.0,
    "Zomato": 1.0,
    "Zepto": 1.1,
    "Blinkit": 1.1,
    "Amazon Flex": 0.9,
    "Flipkart": 0.9,
}

PLATFORM_STATUS = {
    "Swiggy": {
        "uptime": 99.1,
        "last_outage": "2026-03-28",
        "outage_hours": 2.4,
        "outage_active": False,
    },
    "Zomato": {
        "uptime": 99.4,
        "last_outage": "2026-03-15",
        "outage_hours": 1.8,
        "outage_active": False,
    },
    "Zepto": {
        "uptime": 98.7,
        "last_outage": "2026-04-01",
        "outage_hours": 3.1,
        "outage_active": True,
    },
    "Blinkit": {
        "uptime": 98.9,
        "last_outage": "2026-03-22",
        "outage_hours": 2.0,
        "outage_active": False,
    },
    "Amazon Flex": {
        "uptime": 99.6,
        "last_outage": "2026-02-10",
        "outage_hours": 1.2,
        "outage_active": False,
    },
    "Flipkart": {
        "uptime": 99.2,
        "last_outage": "2026-03-05",
        "outage_hours": 1.5,
        "outage_active": False,
    },
}

# ---------------------------------------------------------------------------
# Mock weather data (simulates OpenWeatherMap + CPCB AQI responses)
# ---------------------------------------------------------------------------

WEATHER_MOCK = {
    "Mumbai": {
        "temp": 33,
        "rain": 78,
        "aqi": 142,
        "description": "Heavy Rain",
        "icon": "rain",
    },
    "Delhi": {
        "temp": 44,
        "rain": 0,
        "aqi": 385,
        "description": "Severe Haze",
        "icon": "haze",
    },
    "Hyderabad": {
        "temp": 38,
        "rain": 12,
        "aqi": 95,
        "description": "Partly Cloudy",
        "icon": "cloud",
    },
    "Bengaluru": {
        "temp": 29,
        "rain": 45,
        "aqi": 88,
        "description": "Moderate Rain",
        "icon": "rain_light",
    },
    "Chennai": {
        "temp": 35,
        "rain": 62,
        "aqi": 110,
        "description": "Heavy Rain",
        "icon": "rain",
    },
    "Kolkata": {
        "temp": 32,
        "rain": 55,
        "aqi": 198,
        "description": "Rain + Haze",
        "icon": "rain",
    },
    "Pune": {
        "temp": 36,
        "rain": 20,
        "aqi": 76,
        "description": "Light Rain",
        "icon": "rain_light",
    },
    "Ahmedabad": {
        "temp": 42,
        "rain": 0,
        "aqi": 155,
        "description": "Hot & Hazy",
        "icon": "sun",
    },
}

# ---------------------------------------------------------------------------
# Historical disruption data (8 months, used in Premium Calculator chart)
# ---------------------------------------------------------------------------

HISTORICAL_DISRUPTIONS = {
    "Mumbai": [4.2, 3.8, 5.1, 6.3, 5.5, 4.9, 6.8, 5.2],
    "Delhi": [2.1, 1.8, 3.2, 4.5, 5.1, 4.8, 3.2, 2.9],
    "Hyderabad": [1.2, 1.5, 2.1, 3.4, 2.8, 1.9, 1.5, 1.2],
    "Bengaluru": [2.8, 3.1, 2.5, 3.8, 4.2, 3.5, 2.9, 2.4],
    "Chennai": [3.5, 4.1, 3.8, 5.2, 6.1, 5.5, 4.8, 3.9],
    "Kolkata": [3.8, 4.5, 5.2, 6.8, 7.1, 6.5, 5.8, 4.9],
    "Pune": [1.5, 1.8, 2.3, 3.1, 2.8, 2.1, 1.9, 1.6],
    "Ahmedabad": [0.8, 1.1, 1.5, 2.8, 3.1, 2.5, 1.8, 1.2],
}

MONTH_LABELS = ["Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar", "Apr"]

# ---------------------------------------------------------------------------
# Seed workers (demo fraud detection database)
# ---------------------------------------------------------------------------

SEED_WORKERS = [
    {
        "id": "WRK-001",
        "name": "Ravi Kumar",
        "phone": "9876543210",
        "city": "Delhi",
        "platform": "Swiggy",
        "registered_zone": "Delhi NCR",
        "daily_earnings": 850,
        "trust_score": 78,
        "gps_active": True,
        "login_active": True,
        "fraud_flag": False,
        "fraud_reason": None,
        "risk_profile": {
            "zone": "HIGH",
            "score": 72,
            "multiplier": 1.3,
            "flood_risk": False,
        },
        "plan": "Standard",
        "premium": 99,
        "max_payout": 2000,
    },
    {
        "id": "WRK-002",
        "name": "Priya Sharma",
        "phone": "9123456780",
        "city": "Mumbai",
        "platform": "Zomato",
        "registered_zone": "Mumbai West",
        "daily_earnings": 720,
        "trust_score": 31,
        "gps_active": False,
        "login_active": False,
        "fraud_flag": True,
        "fraud_reason": "GPS mismatch + no platform login detected",
        "risk_profile": {
            "zone": "HIGH",
            "score": 85,
            "multiplier": 1.4,
            "flood_risk": True,
        },
        "plan": "Basic",
        "premium": 49,
        "max_payout": 1000,
    },
    {
        "id": "WRK-003",
        "name": "Arjun Patel",
        "phone": "9988776655",
        "city": "Delhi",
        "platform": "Blinkit",
        "registered_zone": "Delhi NCR",
        "daily_earnings": 900,
        "trust_score": 45,
        "gps_active": True,
        "login_active": False,
        "fraud_flag": True,
        "fraud_reason": "Platform login inactive - possible ghost claim",
        "risk_profile": {
            "zone": "HIGH",
            "score": 68,
            "multiplier": 1.1,
            "flood_risk": False,
        },
        "plan": "Premium",
        "premium": 149,
        "max_payout": 3000,
    },
]

# ---------------------------------------------------------------------------
# Plan definitions
# ---------------------------------------------------------------------------

PLAN_DETAILS = {
    "Basic": {"base_price": 49, "max_payout": 1500},
    "Standard": {"base_price": 99, "max_payout": 3000},
    "Premium": {"base_price": 149, "max_payout": 5000},
}

# ---------------------------------------------------------------------------
# Claim severity by trigger type (used in payout calculation)
# ---------------------------------------------------------------------------

TRIGGER_SEVERITY = {
    "Heavy Rain (78mm)": 0.40,
    "Heatwave (46°C)": 0.30,
    "Severe AQI (405)": 0.25,
    "Flood Alert": 0.60,
    "Platform Outage": 0.50,
}
