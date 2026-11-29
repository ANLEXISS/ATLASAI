"""Weather lookup and deterministic rain-risk calculation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def estimate_rain_risk(data: dict[str, Any]) -> int:
    current = data.get("current", {})
    condition = str(current.get("condition", {}).get("text", "")).casefold()
    precipitation = float(current.get("precip_mm", 0) or 0)
    humidity = float(current.get("humidity", 0) or 0)
    score = 0
    if "rain" in condition or "drizzle" in condition or precipitation > 0:
        if precipitation > 5:
            score = 70
        elif precipitation > 2:
            score = 50
        elif precipitation > 0.5:
            score = 30
        else:
            score = 10
    if humidity > 80:
        score += 10
    elif humidity > 60:
        score += 5
    return min(score, 100)


@dataclass(slots=True)
class WeatherService:
    api_key: str
    city: str | None = None
    ipinfo_token: str | None = None
    timeout: float = 8.0

    def _resolve_city(self) -> str:
        if self.city:
            return self.city
        if not self.ipinfo_token:
            raise RuntimeError("Set ATLAS_CITY or ATLAS_IPINFO_TOKEN for weather lookup")
        import requests

        try:
            response = requests.get(
                "https://ipinfo.io/json",
                params={"token": self.ipinfo_token},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.RequestException:
            raise RuntimeError("Location service request failed") from None
        city = response.json().get("city")
        if not city:
            raise RuntimeError("The location service did not return a city")
        return str(city)

    def current_summary(self) -> str:
        import requests

        city = self._resolve_city()
        try:
            response = requests.get(
                "https://api.weatherapi.com/v1/current.json",
                params={"key": self.api_key, "q": city, "aqi": "no"},
                timeout=self.timeout,
            )
            response.raise_for_status()
        except requests.RequestException:
            raise RuntimeError("Weather service request failed") from None
        data = response.json()
        current = data["current"]
        return (
            f"Current weather in {city} is {current['condition']['text']} "
            f"with a temperature of {current['temp_c']} degrees Celsius. "
            f"Estimated rain risk: {estimate_rain_risk(data)} percent."
        )
