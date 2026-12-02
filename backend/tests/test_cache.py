"""SerpApi caching: second identical search is served from Redis, and Redis outages don't break search."""
from datetime import date

import pytest
import redis

from app.providers import cache, serpapi


class FakeRedis:
    def __init__(self):
        self.data, self.ttls = {}, {}

    def get(self, key):
        return self.data.get(key)

    def set(self, key, value, ex=None):
        self.data[key] = value.encode()
        self.ttls[key] = ex


class DownRedis:
    def get(self, key):
        raise redis.ConnectionError("down")

    def set(self, key, value, ex=None):
        raise redis.ConnectionError("down")


@pytest.fixture
def api(monkeypatch):
    """Replace the real HTTP call and the DB log; count what happens."""
    calls, logged = [], []
    monkeypatch.setenv("USE_FIXTURES", "0")
    monkeypatch.setattr(serpapi, "_call_api", lambda params: calls.append(params) or {"best_flights": [{}]})
    monkeypatch.setattr(serpapi, "_log_search", lambda params, cache_hit, data: logged.append(cache_hit))
    return calls, logged


def search():
    return serpapi.fetch_flights("ICN", ["JFK", "EWR"], date(2027, 1, 15))


def test_second_identical_search_hits_the_cache(monkeypatch, api):
    calls, logged = api
    fake = FakeRedis()
    monkeypatch.setattr(cache, "_client", fake)

    assert search() == search()
    assert len(calls) == 1  # one paid API call
    assert logged == [False, True]  # miss, then hit
    assert list(fake.ttls.values()) == [6 * 60 * 60]


def test_redis_down_still_searches(monkeypatch, api):
    calls, logged = api
    monkeypatch.setattr(cache, "_client", DownRedis())
    assert search() == {"best_flights": [{}]}
    assert len(calls) == 1 and logged == [False]


def test_cache_key_ignores_api_key_and_param_order():
    a = cache.cache_key({"engine": "google_flights", "outbound_date": "2027-01-15", "api_key": "secret"})
    b = cache.cache_key({"outbound_date": "2027-01-15", "engine": "google_flights"})
    assert a == b
    assert a.startswith("serpapi:google_flights:")
    assert "secret" not in a


def test_different_dates_get_different_keys():
    a = cache.cache_key({"engine": "google_flights", "outbound_date": "2027-01-15"})
    b = cache.cache_key({"engine": "google_flights", "outbound_date": "2027-01-16"})
    assert a != b


def test_fixture_mode_never_calls_the_api(monkeypatch, api):
    calls, _ = api
    monkeypatch.setenv("USE_FIXTURES", "1")
    assert search() is not None  # read from fixtures/
    assert calls == []


def test_auto_mode_reads_saved_dates_and_calls_the_api_for_new_ones(monkeypatch, api):
    calls, _ = api
    monkeypatch.setattr(cache, "_client", FakeRedis())
    monkeypatch.setenv("USE_FIXTURES", "auto")
    assert "best_flights" in serpapi.fetch_flights("ICN", ["JFK", "EWR"], date(2027, 1, 15))
    assert calls == []  # saved fixture, no quota
    serpapi.fetch_flights("ICN", ["JFK", "EWR"], date(2027, 2, 1))
    assert len(calls) == 1  # no fixture for this date, real call


def test_offline_mode_returns_none_for_unsaved_dates(monkeypatch, api):
    calls, _ = api
    monkeypatch.setenv("USE_FIXTURES", "1")
    assert serpapi.fetch_flights("ICN", ["JFK", "EWR"], date(2027, 2, 1)) is None
    assert calls == []
