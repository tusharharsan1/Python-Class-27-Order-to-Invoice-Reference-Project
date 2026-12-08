import pytest
from fastapi.testclient import TestClient

from app.core.errors import AuthServiceError
from app.core.security import current_user
from app.main import app
from app.routers.products import get_ai_service, get_product_service
from app.services.product_service import ProductService
from tests.test_products_api import LIP_GLOSS_ID, EmptyCache, FakeProductRepository


class FakeAi:
    def __init__(self, pitch):
        self.pitch = pitch

    async def make_pitch(self, product):
        return self.pitch


def make_client(pitch):
    app.dependency_overrides[current_user] = lambda: {"role": "USER"}
    app.dependency_overrides[get_product_service] = lambda: ProductService(FakeProductRepository(), None, EmptyCache())
    app.dependency_overrides[get_ai_service] = lambda: FakeAi(pitch)
    return TestClient(app)


@pytest.fixture(autouse=True)
def clean():
    yield
    app.dependency_overrides.clear()


def test_a_real_pitch_says_ai():
    body = make_client("Buy it!").get(f"/api/v1/products/{LIP_GLOSS_ID}/pitch").json()
    assert body["source"] == "ai" and body["notification"] == "Buy it!"


def test_when_groq_did_not_help_the_caller_is_told_it_is_a_fallback():
    body = make_client(None).get(f"/api/v1/products/{LIP_GLOSS_ID}/pitch").json()
    assert body["source"] == "fallback" and "Lip Gloss" in body["notification"]


def test_a_dead_login_service_is_a_503_with_a_retry_after_header():
    def dead():
        raise AuthServiceError("The login service is not available right now")

    client = make_client("x")
    app.dependency_overrides[current_user] = dead
    response = client.get(f"/api/v1/products/{LIP_GLOSS_ID}/pitch")
    assert response.status_code == 503
    assert response.headers["retry-after"] == "10"
    assert response.json()["error"]["message"] == "The login service is not available right now"
