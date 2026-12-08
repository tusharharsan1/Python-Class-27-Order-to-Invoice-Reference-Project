from app.core.breaker import CircuitBreaker


def test_after_the_rest_only_one_call_may_try(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr("app.core.breaker.time.monotonic", lambda: now[0])
    breaker = CircuitBreaker(failures=1, rest_seconds=10)
    breaker.failure()
    now[0] += 11

    assert breaker.allow() is True    # the first call may try
    assert breaker.allow() is False   # a second call must wait for the result of the first
