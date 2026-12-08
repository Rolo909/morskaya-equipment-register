import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from io import BytesIO
from threading import Event
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .weather import get_weather


NOW = datetime(2026, 12, 8, 18, 7, tzinfo=UTC)
VALID_AT = "2026-12-08T21:00:00+03:00"


def model_response(temperature=-8.3, age=timedelta(minutes=7), unit="°C", interval=900):
    return BytesIO(json.dumps({
        "current": {
            "time": int((NOW - age).timestamp()),
            "interval": interval,
            "temperature_2m": temperature,
        },
        "current_units": {"temperature_2m": unit},
    }).encode())


@override_settings(OPEN_METEO_API_KEY="")
class RostovWeatherTests(TestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.enterContext(patch("equipment.weather.timezone.now", return_value=NOW))
        self.url = reverse("rostov_weather")

    def test_fetches_centred_city_estimate_and_preserves_temperature_and_time(self):
        with patch("equipment.weather.urlopen", side_effect=[model_response()]) as upstream:
            response = self.client.get(self.url)

        address = urlsplit(upstream.call_args.args[0])
        params = parse_qs(address.query)
        self.assertEqual(address.netloc, "api.open-meteo.com")
        self.assertEqual(params["latitude"], ["47.21997"])
        self.assertEqual(params["longitude"], ["39.70769"])
        self.assertEqual(params["current"], ["temperature_2m"])
        self.assertEqual(params["models"], ["best_match"])
        self.assertEqual(upstream.call_args.kwargs["timeout"], 3)
        self.assertEqual(response.json(), {
            "status": "current",
            "temperature_c": -8.3,
            "valid_at": VALID_AT,
        })

    @override_settings(OPEN_METEO_API_KEY="test-placeholder")
    def test_configured_key_selects_the_commercial_endpoint_on_the_server(self):
        with patch("equipment.weather.urlopen", return_value=model_response()) as upstream:
            response = self.client.get(self.url)

        address = urlsplit(upstream.call_args.args[0])
        self.assertEqual(address.netloc, "customer-api.open-meteo.com")
        self.assertEqual(parse_qs(address.query)["apikey"], ["test-placeholder"])
        self.assertNotContains(response, "test-placeholder")

    def test_reuses_recent_server_response_without_browser_caching(self):
        with patch("equipment.weather.urlopen", side_effect=[model_response()]) as upstream:
            first = self.client.get(self.url)
            second = self.client.get(self.url)

        self.assertEqual(first.json(), second.json())
        self.assertEqual(second.headers["Cache-Control"], "no-store")
        upstream.assert_called_once()

    def test_concurrent_weather_requests_share_one_upstream_read(self):
        fetch_started = Event()
        second_saw_empty_cache = Event()

        def watched_get(key):
            value = cache.get(key)
            if key == "rostov_weather:response" and value is None and fetch_started.is_set():
                second_saw_empty_cache.set()
            return value

        def delayed_model_response(*args, **kwargs):
            fetch_started.set()
            if not second_saw_empty_cache.wait(timeout=5):
                raise AssertionError("The second request did not reach the empty cache")
            return model_response()

        with (
            patch("equipment.weather.cache") as weather_cache,
            patch("equipment.weather.urlopen", side_effect=delayed_model_response) as upstream,
            ThreadPoolExecutor(max_workers=2) as workers,
        ):
            weather_cache.get.side_effect = watched_get
            weather_cache.set.side_effect = cache.set
            first = workers.submit(get_weather)
            self.assertTrue(fetch_started.wait(timeout=5))
            second = workers.submit(get_weather)
            first_result = first.result(timeout=5)
            second_result = second.result(timeout=5)

        self.assertEqual(first_result, second_result)
        self.assertEqual(first_result["status"], "current")
        upstream.assert_called_once()

    def test_retains_last_value_with_explicit_stale_status_when_upstream_times_out(self):
        with patch("equipment.weather.urlopen", return_value=model_response()):
            self.client.get(self.url)
        cache.delete("rostov_weather:response")

        with patch("equipment.weather.urlopen", side_effect=TimeoutError):
            with self.assertLogs("equipment.weather", level="WARNING"):
                response = self.client.get(self.url)

        self.assertEqual(response.json(), {
            "status": "stale",
            "temperature_c": -8.3,
            "valid_at": VALID_AT,
        })

    def test_out_of_order_provider_response_does_not_replace_newer_reading(self):
        older = model_response(temperature=-14, age=timedelta(minutes=17))
        with patch("equipment.weather.urlopen", side_effect=[model_response(), older]):
            self.client.get(self.url)
            cache.delete("rostov_weather:response")

            with self.assertLogs("equipment.weather", level="WARNING"):
                response = self.client.get(self.url)

        self.assertEqual(response.json(), {
            "status": "stale",
            "temperature_c": -8.3,
            "valid_at": VALID_AT,
        })

    def test_expired_cached_temperature_is_not_shown(self):
        with patch("equipment.weather.urlopen", return_value=model_response()):
            self.client.get(self.url)
        cache.delete("rostov_weather:response")

        with patch("equipment.weather.timezone.now", return_value=NOW + timedelta(hours=6)):
            with patch("equipment.weather.urlopen", side_effect=TimeoutError):
                with self.assertLogs("equipment.weather", level="WARNING"):
                    response = self.client.get(self.url)

        self.assertEqual(response.json(), {"status": "unavailable"})

    def test_old_fahrenheit_and_malformed_payloads_are_not_shown_as_current(self):
        for payload in (
            model_response(age=timedelta(hours=1)),
            model_response(age=-timedelta(minutes=5)),
            model_response(unit="°F"),
            model_response(temperature=True),
            model_response(interval=0),
            BytesIO(b"not-json"),
            BytesIO(b" " * 16_385),
        ):
            with self.subTest(payload=payload):
                cache.clear()
                with patch("equipment.weather.urlopen", return_value=payload):
                    with self.assertLogs("equipment.weather", level="WARNING"):
                        response = self.client.get(self.url)

                self.assertEqual(response.json(), {"status": "unavailable"})

    def test_weather_failure_without_cached_reading_does_not_affect_home(self):
        with patch("equipment.weather.urlopen", side_effect=TimeoutError) as upstream:
            home = self.client.get(reverse("home"))
            upstream.assert_not_called()
            with self.assertLogs("equipment.weather", level="WARNING"):
                response = self.client.get(self.url)

        self.assertContains(home, "Реестр оборудования")
        self.assertEqual(response.json(), {"status": "unavailable"})
