import pytest
import respx
from redis.exceptions import TimeoutError

from app.core.errors import TooManySearchesError
from app.main import app
from app.services.embedding_client import EmbeddingClient
from app.services.rate_limiter import RateLimiter
from tests.test_meaning_api import EMBED, MEANING


async def test_five_calls_pass_and_the_sixth_waits(redis):
    limiter = RateLimiter(redis)

    waits = [await limiter.seconds_to_wait("user:1") for _ in range(6)]

    assert waits[:5] == [0] * 5
    assert 59 <= waits[5] <= 60


async def test_each_caller_has_their_own_counter(redis):
    limiter = RateLimiter(redis)
    for _ in range(6):
        await limiter.seconds_to_wait("user:1")

    assert await limiter.seconds_to_wait("user:2") == 0


async def test_when_redis_fails_there_is_no_limit(redis, mocker):
    mocker.patch.object(redis, "incr", side_effect=TimeoutError("too slow"))

    assert await RateLimiter(redis).seconds_to_wait("user:1") == 0


def test_the_error_says_how_long():
    error = TooManySearchesError(42)

    assert (error.status_code, error.seconds, str(error)) == (429, 42, "Too many searches. Try again in 42 seconds.")


@pytest.mark.db
@respx.mock
async def test_the_sixth_search_of_a_minute_is_a_429_with_retry_after(client):
    respx.post(EMBED).respond(json={"embeddings": [{"values": [0, 8, 0]}]})
    app.state.embedder = EmbeddingClient("test-key")

    answers = [await client.get(MEANING, params={"query": "a lamp"}) for _ in range(6)]
    await app.state.embedder.close()

    assert [answer.status_code for answer in answers] == [200] * 5 + [429]
    assert 1 <= int(answers[5].headers["Retry-After"]) <= 60
