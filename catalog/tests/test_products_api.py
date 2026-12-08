from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.core.ids import new_id
from app.db.models import Category, Product
from app.main import app
from app.routers.products import get_product_service
from app.services.product_service import ProductService


LIP_GLOSS_ID = new_id()


class FakeProductRepository:
    def __init__(self):
        lip_gloss = Product(id=LIP_GLOSS_ID, title="Lip Gloss", price=Decimal("5.00"), stock=3, category=Category(name="beauty"))
        self.products = {LIP_GLOSS_ID: lip_gloss}

    async def get_by_id(self, product_id):
        return self.products.get(product_id)

    async def search(self, query):
        return list(self.products.values())


class EmptyCache:
    """A cache that never has anything, so every read goes to the repository."""
    async def get(self, product_id):
        return None

    async def save(self, product_id, product):
        pass


@pytest.fixture
def client():
    app.dependency_overrides[get_product_service] = lambda: ProductService(FakeProductRepository(), None, EmptyCache())
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_get_one_product(client):
    response = client.get(f"/api/v1/products/{LIP_GLOSS_ID}")
    assert response.status_code == 200
    assert response.json()["title"] == "Lip Gloss"
    assert response.json()["low_stock"] is True


def test_unknown_product_is_404(client):
    unknown = new_id()
    response = client.get(f"/api/v1/products/{unknown}")
    assert response.status_code == 404
    assert response.json()["error"]["message"] == f"Product {unknown} not found"


@pytest.mark.parametrize("product_id", ["1", "0", "not-a-uuid"])
def test_an_id_that_is_not_a_uuid_is_422(client, product_id):
    response = client.get(f"/api/v1/products/{product_id}")
    assert response.status_code == 422


@pytest.mark.parametrize("query", ["size=0", "size=101", "page=-1", "sort_by=nonsense"])
def test_bad_query_is_422(client, query):
    response = client.get(f"/api/v1/products?{query}")
    assert response.status_code == 422


def test_list_returns_a_page(client):
    response = client.get("/api/v1/products?size=5")
    assert response.status_code == 200
    assert [product["title"] for product in response.json()] == ["Lip Gloss"]
