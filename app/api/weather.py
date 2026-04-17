"""
Weather monitoring, platform status, and flood advisory API routes.
These mock downstream APIs (OpenWeatherMap, CPCB, NDMA, Swiggy/Zomato).
"""

from fastapi import APIRouter

from app.services.business import (
    fetch_weather,
    fetch_platform_status,
    fetch_flood_advisory,
    fetch_all_data,
)

router = APIRouter(prefix="/weather", tags=["Weather & Monitoring"])


@router.get("/current/{city}", summary="Get current weather for a city")
def api_weather(city: str):
    """
    Mock downstream call to OpenWeatherMap + CPCB AQI API.
    Returns temperature, rainfall, AQI, and description for the given city.

    In production: this would make actual HTTP calls to:
      - https://api.openweathermap.org/data/2.5/weather?q={city}
      - https://api.data.gov.in/resource/aqi-india?city={city}
    """
    return fetch_weather(city)


@router.get("/platform/{platform}", summary="Get platform status")
def api_platform_status(platform: str):
    """
    Mock downstream call to delivery platform status API.
    Returns uptime percentage, last outage date, and whether
    an outage is currently active.

    In production: this would poll Swiggy/Zomato's internal status endpoints.
    """
    return fetch_platform_status(platform)


@router.get("/flood/{city}", summary="Get NDMA flood advisory")
def api_flood_advisory(city: str):
    """
    Mock downstream call to NDMA (National Disaster Management Authority)
    flood advisory API.

    In production: this would check https://ndma.gov.in/api/flood-alerts
    """
    return fetch_flood_advisory(city)


@router.get("/all", summary="Get all monitoring data at once")
def api_all_data(city: str = "Mumbai", platform: str = "Swiggy"):
    """
    Combined endpoint: returns weather + platform status + flood advisory
    in a single response. Used by the dashboard and weather monitor pages
    to reduce the number of API calls.
    """
    return fetch_all_data(city, platform)
