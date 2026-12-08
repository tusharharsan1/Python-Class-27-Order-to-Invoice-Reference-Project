from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.core.errors import ProductNotFoundError
from app.core.security import current_user
from app.main import app
from app.routers.products import get_product_service
from app.services.product_service import ProductService

NEW_PEN = {"title": "Pen", "price": "2.00", "stock": 5}


@pytest.fixture
def service(mocker):
    return mocker.create_autospec(ProductService, instance=True)


@pytest.fixture
def client(service):
    app.dependency_overrides[get_product_service] = lambda: service
    with TestClient(app) as client:  # the lifespan runs, so app.state.ai exists
        yield client
    app.dependency_overrides.clear()


def log_in_as(role):
    app.dependency_overrides[current_user] = lambda: {"email": "a@b.c", "role": role}


def test_a_customer_cannot_create_a_product(client, service):
    log_in_as("CUSTOMER")

    response = client.post("/api/v1/products", json=NEW_PEN)

    assert response.status_code == 403
    service.create.assert_not_awaited()


def test_no_token_means_401_and_nothing_is_saved(client, service):
    response = client.post("/api/v1/products", json=NEW_PEN)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    service.create.assert_not_awaited()


def test_an_admin_creates_a_product(client, service):
    log_in_as("ADMIN")
    service.create.return_value = {"id": uuid4(), "title": "Pen", "price": Decimal("2.00"), "stock": 5, "low_stock": True}

    response = client.post("/api/v1/products", json=NEW_PEN)

    assert response.status_code == 201
    assert response.json()["title"] == "Pen"
    service.create.assert_awaited_once()
    assert service.create.await_args.args[0].price == Decimal("2.00")


def test_a_bad_body_is_422_and_nothing_is_saved(client, service):
    log_in_as("ADMIN")

    response = client.post("/api/v1/products", json={"title": "Pe", "price": -1, "stock": 5})

    assert response.status_code == 422
    service.create.assert_not_awaited()


def test_a_missing_product_is_404_with_our_error_body(client, service):
    missing = uuid4()
    service.get_by_id.side_effect = ProductNotFoundError(f"Product {missing} not found")

    response = client.get(f"/api/v1/products/{missing}")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": 404, "message": f"Product {missing} not found"}}
