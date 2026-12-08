import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.security import current_user
from app.main import app
from app.routers.products import get_product_service
from app.services.product_service import ProductService
from tests.test_groq import GROQ, groq_says
from tests.test_products_api import LIP_GLOSS_ID, EmptyCache, FakeProductRepository


@pytest.fixture
def client():
    app.dependency_overrides[current_user] = lambda: {"role": "USER"}
    app.dependency_overrides[get_product_service] = lambda: ProductService(FakeProductRepository(), None, EmptyCache())
    with TestClient(app) as client:  # the lifespan runs: the shop makes its own httpx clients, and respx still sits under them
        yield client
    app.dependency_overrides.clear()


def test_the_pitch_route_says_ai_when_groq_answers(client, respx_mock):
    respx_mock.post(GROQ).mock(return_value=groq_says("Shine bright for $5!"))

    body = client.get(f"/api/v1/products/{LIP_GLOSS_ID}/pitch").json()

    assert body["source"] == "ai"
    assert body["notification"] == "Shine bright for $5!"


def test_the_pitch_route_says_fallback_when_groq_is_down(client, respx_mock):
    respx_mock.post(GROQ).mock(side_effect=httpx.ConnectTimeout("too slow"))

    body = client.get(f"/api/v1/products/{LIP_GLOSS_ID}/pitch").json()

    assert body["source"] == "fallback"
    assert "Lip Gloss" in body["notification"]
