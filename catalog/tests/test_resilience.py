import asyncio

import httpx
import pytest

from app.core.breaker import CircuitBreaker
from app.services.ai_service import AiService

PRODUCT = {"id": 1, "title": "Pen", "category": "office", "price": 2, "description": "A pen"}


# --- the breaker (we move the clock by hand, so no test waits) -------------------------------------------------

class Clock:
    now = 1000.0

    def __call__(self):
        return self.now


@pytest.fixture
def clock(monkeypatch):
    fake = Clock()
    monkeypatch.setattr("app.core.breaker.time.monotonic", fake)
    return fake


def test_breaker_opens_after_five_failures_in_a_row(clock):
    breaker = CircuitBreaker(failures=5, rest_seconds=10)
    for _ in range(4):
        breaker.failure()
    assert breaker.state == "CLOSED"
    breaker.failure()
    assert breaker.state == "OPEN" and not breaker.allow()


def test_a_success_in_between_resets_the_count(clock):
    breaker = CircuitBreaker(failures=3)
    breaker.failure()
    breaker.failure()
    breaker.success()
    breaker.failure()
    breaker.failure()
    assert breaker.state == "CLOSED"


def test_after_the_rest_one_try_is_allowed_and_a_success_closes(clock):
    breaker = CircuitBreaker(failures=1, rest_seconds=10)
    breaker.failure()
    clock.now += 9
    assert breaker.state == "OPEN"
    clock.now += 2
    assert breaker.state == "HALF_OPEN" and breaker.allow()
    breaker.success()
    assert breaker.state == "CLOSED"


def test_a_failed_try_after_the_rest_opens_it_again(clock):
    breaker = CircuitBreaker(failures=1, rest_seconds=10)
    breaker.failure()
    clock.now += 11
    breaker.failure()
    assert breaker.state == "OPEN"


# --- the Groq friend: never retried, but it has a breaker and a fallback ----------------------------------------

def make_ai(code):
    calls = []

    def handler(request):
        calls.append(code)
        return httpx.Response(code, json={"choices": [{"message": {"content": "Buy a pen!"}}]})

    return AiService(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "key", "http://groq"), calls


def test_a_good_answer_is_the_pitch():
    ai, calls = make_ai(200)
    assert asyncio.run(ai.make_pitch(PRODUCT)) == "Buy a pen!"


def test_a_failed_call_gives_none_so_the_caller_can_say_it_is_a_fallback():
    ai, calls = make_ai(500)
    assert asyncio.run(ai.make_pitch(PRODUCT)) is None and calls == [500]


def test_five_failures_open_the_breaker_and_the_sixth_call_never_leaves_the_shop():
    ai, calls = make_ai(500)
    for _ in range(6):
        asyncio.run(ai.make_pitch(PRODUCT))
    assert len(calls) == 5 and ai.breaker.state == "OPEN"
