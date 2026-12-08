import asyncio

import httpx
import pytest
from redis.exceptions import ConnectionError

from app.services.meaning_search import MeaningSearchService
from app.services.query_vector_store import QueryVectorStore


class SlowGemini:
    """Counts the calls, and needs a moment for each one."""
    def __init__(self, error=None):
        self.calls, self.error = 0, error

    async def embed(self, texts, kind):
        self.calls += 1
        await asyncio.sleep(0.2)
        if self.error:
            raise self.error
        return [[0.1, 0.2, 0.3]]


def service_with(redis, gemini):
    return MeaningSearchService(None, gemini, None, QueryVectorStore(redis))


async def test_the_same_sentence_asks_gemini_once(redis):
    gemini = SlowGemini()
    service = service_with(redis, gemini)

    first = await service.numbers_of("Something for my eyes")
    second = await service.numbers_of("  something for my EYES ")

    assert first == second == [0.1, 0.2, 0.3]
    assert gemini.calls == 1
    assert 86390 <= await redis.ttl("shopnest:query:something for my eyes") <= 86400


async def test_twenty_searches_at_the_same_moment_make_one_call(redis):
    gemini = SlowGemini()
    service = service_with(redis, gemini)

    answers = await asyncio.gather(*[service.numbers_of("a new sentence") for _ in range(20)])

    assert answers == [[0.1, 0.2, 0.3]] * 20
    assert gemini.calls == 1
    assert await redis.keys("*:lock") == []


async def test_a_failed_answer_is_not_saved_and_the_lock_is_gone(redis):
    service = service_with(redis, SlowGemini(httpx.ConnectError("no network")))

    with pytest.raises(httpx.ConnectError):
        await service.numbers_of("a lamp")
    assert await redis.dbsize() == 0


async def test_when_redis_is_down_the_search_still_works(redis, mocker):
    mocker.patch.object(redis, "execute_command", side_effect=ConnectionError("Redis is gone"))
    gemini = SlowGemini()

    assert await service_with(redis, gemini).numbers_of("a lamp") == [0.1, 0.2, 0.3]
    assert gemini.calls == 1
