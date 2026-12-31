"""The day's weather from Apple Weather (WeatherKit's REST API, 500,000 questions a month with the developer membership).

The app sends its place rounded to about 10 km; it is rounded again here, isn't written anywhere and Apple isn't told who
asks. Only the weather of a place is remembered for half an hour, in memory, without whose place it was.

Where the app shows it, Apple's name and the link to its sources must stand beside it (components/WeatherCredit.tsx)."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo, available_timezones

import httpx
import jwt
from pydantic import BaseModel, Field

from . import apple

log = logging.getLogger("sensea")

SERVICE_ID = os.getenv("APPLE_WEATHER_ID", "").strip() or "com.alimertyasar.sensea.weather"  # a Services ID, not a secret
URL = "https://weatherkit.apple.com/api/v1/weather/en/{lat}/{lon}"
KEEP_S = 1800
KEEP = 5000  # places
PER_DAY = int(os.getenv("SENSEA_WEATHER_PER_DAY", "15000"))  # 500,000 a month
WINDY = 35  # km/h

ZONES = available_timezones()
_kept: dict[tuple, tuple[float, dict]] = {}
_asking: dict[tuple, asyncio.Task] = {}
_day = ["", 0]


class PlaceIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    tz: str = Field(default="UTC", max_length=64)


class NoWeather(Exception):
    pass


def condition(code: str, wind: float = 0) -> str:
    """Apple's condition names in the app's seven."""
    c = code.lower()
    if any(w in c for w in ("storm", "hurricane")):
        return "storm"
    if any(w in c for w in ("snow", "flurries", "blizzard", "sleet", "wintry")):
        return "snow"
    if any(w in c for w in ("rain", "drizzle", "showers", "hail")):
        return "rain"
    if c in ("foggy", "haze", "smoky"):
        return "fog"
    if wind >= WINDY or c in ("windy", "blowingdust"):
        return "wind"
    return "cloudy" if "cloudy" in c else "clear"


def read(d: dict, tz: str) -> dict:
    now, days = d["currentWeather"], {}
    for x in d.get("forecastDaily", {}).get("days", [])[:9]:
        date = datetime.fromisoformat(x["forecastStart"].replace("Z", "+00:00")).astimezone(ZoneInfo(tz)).date().isoformat()
        days[date] = {"temp_c": round((x["temperatureMax"] + x["temperatureMin"]) / 2), "condition": condition(x["conditionCode"])}
    return {"now": {"temp_c": round(now["temperature"]), "condition": condition(now["conditionCode"], now.get("windSpeed") or 0)}, "days": days}


async def _ask(key: tuple) -> dict:
    lat, lon, tz = key
    today = time.strftime("%Y-%m-%d")
    if _day[0] != today:
        _day[:] = [today, 0]
    if _day[1] >= PER_DAY:
        raise NoWeather
    _day[1] += 1
    try:
        token = apple.sign(SERVICE_ID, 600, id=f"{apple.TEAM_ID}.{SERVICE_ID}")
        async with httpx.AsyncClient(timeout=7) as c:
            r = await c.get(URL.format(lat=lat, lon=lon), params={"dataSets": "currentWeather,forecastDaily", "timezone": tz},
                            headers={"Authorization": f"Bearer {token}"})
        if r.status_code != 200:
            log.warning("weather failed: %s", r.status_code)  # never the address: the place is in it
            raise NoWeather
        out = read(r.json(), tz)
    except (httpx.HTTPError, jwt.PyJWTError, ValueError, KeyError, TypeError) as e:
        log.warning("weather failed: %s", type(e).__name__)
        raise NoWeather from None
    now = time.monotonic()
    for k in [k for k, (at, _) in _kept.items() if now - at > KEEP_S] or list(_kept)[:len(_kept) - KEEP + 1]:
        _kept.pop(k, None)
    _kept[key] = (now, out)
    return out


async def at(place: PlaceIn) -> dict:
    """{"now": {temp_c, condition}, "days": {date: {temp_c, condition}}}. People in one place share one question."""
    if not apple.ready():
        raise NoWeather
    key = (round(place.lat, 1) + 0.0, round(place.lon, 1) + 0.0, place.tz if place.tz in ZONES else "UTC")
    kept = _kept.get(key)
    if kept and time.monotonic() - kept[0] < KEEP_S:
        return kept[1]
    task = _asking.get(key)
    if task is None:
        task = _asking[key] = asyncio.create_task(_ask(key))
        task.add_done_callback(lambda t: (_asking.pop(key, None), t.cancelled() or t.exception()))
    return await asyncio.shield(task)
