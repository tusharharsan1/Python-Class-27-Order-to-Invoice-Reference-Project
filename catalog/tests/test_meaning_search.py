import json

import httpx
import pytest
import respx

from app.services.embedding_client import MODEL, URL, EmbeddingClient
from app.services.meaning_search import cosine

EMBED = f"{URL}/models/{MODEL}:batchEmbedContents"


def test_cosine_of_the_board_example():
    customer, mascara, charger = [0, 8, 0], [1, 9, 0], [9, 0, 1]

    assert round(cosine(customer, mascara), 2) == 0.99
    assert cosine(customer, charger) == 0


def test_cosine_does_not_care_about_the_length_of_the_list():
    assert round(cosine([1, 2, 3], [2, 4, 6]), 6) == 1


@respx.mock
async def test_the_client_sends_every_text_and_the_key_and_reads_the_numbers():
    route = respx.post(EMBED).respond(json={"embeddings": [{"values": [0.1, 0.2]}, {"values": [0.3, 0.4]}]})
    client = EmbeddingClient("test-key")

    numbers = await client.embed(["Mascara", "Charger"], "RETRIEVAL_DOCUMENT")

    sent = json.loads(route.calls.last.request.content)
    assert numbers == [[0.1, 0.2], [0.3, 0.4]]
    assert [r["content"]["parts"][0]["text"] for r in sent["requests"]] == ["Mascara", "Charger"]
    assert {r["taskType"] for r in sent["requests"]} == {"RETRIEVAL_DOCUMENT"}
    assert {r["outputDimensionality"] for r in sent["requests"]} == {768}
    assert route.calls.last.request.headers["x-goog-api-key"] == "test-key"
    await client.close()


@respx.mock
async def test_too_many_requests_is_an_error_that_the_caller_can_catch():
    respx.post(EMBED).respond(429, json={"error": {"code": 429}})
    client = EmbeddingClient("test-key")

    with pytest.raises(httpx.HTTPStatusError) as error:
        await client.embed(["Mascara"], "RETRIEVAL_QUERY")

    assert error.value.response.status_code == 429
    await client.close()


async def test_the_job_waits_and_tries_again_after_a_429(monkeypatch):
    import scripts.embed_products as job

    calls, waits = [], []

    class Flaky:
        async def embed(self, texts, kind):
            calls.append(kind)
            if len(calls) == 1:
                raise httpx.HTTPStatusError("429", request=httpx.Request("POST", EMBED), response=httpx.Response(429))
            return [[1.0] for _ in texts]

    async def no_sleep(seconds):
        waits.append(seconds)

    monkeypatch.setattr(job.asyncio, "sleep", no_sleep)

    assert await job.embed_with_retry(Flaky(), ["a", "b"]) == [[1.0], [1.0]]
    assert waits == [job.WAIT_SECONDS] and calls == ["RETRIEVAL_DOCUMENT"] * 2


async def test_the_job_does_not_retry_a_wrong_key():
    import scripts.embed_products as job

    class Refused:
        async def embed(self, texts, kind):
            raise httpx.HTTPStatusError("403", request=httpx.Request("POST", EMBED), response=httpx.Response(403))

    with pytest.raises(httpx.HTTPStatusError):
        await job.embed_with_retry(Refused(), ["a"])
