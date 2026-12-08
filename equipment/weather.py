import json
import logging
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from threading import Lock
from urllib.parse import urlencode
from urllib.request import urlopen

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone


CITY_COORDINATES = (47.21997, 39.70769)
MAX_CURRENT_AGE = timedelta(minutes=30)
MAX_STALE_AGE = timedelta(hours=6)
CURRENT_TTL = 600
RETRY_TTL = 60
MAX_RESPONSE_BYTES = 16_384

_RESPONSE_KEY = "rostov_weather:response"
_LAST_GOOD_KEY = "rostov_weather:last_good"
_refresh_lock = Lock()
logger = logging.getLogger(__name__)


def _fetch_current():
    params = {
        "latitude": CITY_COORDINATES[0],
        "longitude": CITY_COORDINATES[1],
        "current": "temperature_2m",
        "temperature_unit": "celsius",
        "timeformat": "unixtime",
        "models": "best_match",
    }
    host = "api.open-meteo.com"
    if settings.OPEN_METEO_API_KEY:
        host = "customer-api.open-meteo.com"
        params["apikey"] = settings.OPEN_METEO_API_KEY

    with urlopen(f"https://{host}/v1/forecast?{urlencode(params)}", timeout=3) as response:
        payload = response.read(MAX_RESPONSE_BYTES + 1)
    if len(payload) > MAX_RESPONSE_BYTES:
        raise ValueError("Unexpected response size")
    return _parse_current(json.loads(payload))


def _parse_current(data):
    current = data["current"]
    temperature = current["temperature_2m"]
    timestamp = current["time"]
    interval = current["interval"]
    if data["current_units"]["temperature_2m"] != "°C":
        raise ValueError("Unexpected temperature unit")
    if type(temperature) not in (int, float) or not -90 <= temperature <= 60:
        raise ValueError("Invalid temperature")
    if type(timestamp) is not int or type(interval) is not int or not 1 <= interval <= 3600:
        raise ValueError("Invalid temperature time or interval")

    valid_at = datetime.fromtimestamp(timestamp, tz=UTC)
    age = timezone.now() - valid_at
    if not timedelta(0) <= age < MAX_CURRENT_AGE:
        raise ValueError("Current temperature timestamp is outside the freshness window")
    return temperature, valid_at, interval


def _current_response():
    temperature, valid_at, interval = _fetch_current()
    last_good = cache.get(_LAST_GOOD_KEY)
    if last_good is not None and valid_at < last_good[1]:
        raise ValueError("Current temperature timestamp is older than the last reading")
    cache.set(_LAST_GOOD_KEY, (temperature, valid_at), int(MAX_STALE_AGE.total_seconds()))
    age = (timezone.now() - valid_at).total_seconds()
    until_next_step = max(RETRY_TTL, interval - int(age))
    until_stale = int(MAX_CURRENT_AGE.total_seconds() - age)
    ttl = max(1, min(CURRENT_TTL, until_next_step, until_stale))
    return _format_weather("current", temperature, valid_at), ttl


def _fallback_response():
    last_good = cache.get(_LAST_GOOD_KEY)
    if last_good is not None:
        temperature, valid_at = last_good
        remaining = (valid_at + MAX_STALE_AGE - timezone.now()).total_seconds()
        if remaining >= 1:
            return _format_weather("stale", temperature, valid_at), min(RETRY_TTL, int(remaining))
    return {"status": "unavailable"}, RETRY_TTL


def _format_weather(status, temperature, valid_at):
    return {
        "status": status,
        "temperature_c": temperature,
        "valid_at": timezone.localtime(valid_at).isoformat(),
    }


def get_weather():
    if settings.EQUIPMENT_TEAM_MODE and not settings.OPEN_METEO_API_KEY:
        return {"status": "unavailable"}

    cached = cache.get(_RESPONSE_KEY)
    if cached is not None:
        return cached

    with _refresh_lock:
        cached = cache.get(_RESPONSE_KEY)
        if cached is not None:
            return cached
        try:
            result, ttl = _current_response()
        except (OSError, HTTPException, KeyError, TypeError, ValueError, OverflowError) as error:
            logger.warning("Weather refresh failed (%s)", type(error).__name__)
            result, ttl = _fallback_response()
        cache.set(_RESPONSE_KEY, result, ttl)
        return result
