from decimal import Decimal

import httpx
import pytest

from app.core.errors import SupplierError
from app.services.supplier_service import SupplierService

BASE = "https://supplier.test"
RAW = {"id": 7, "title": "Pen", "description": "A blue pen", "category": "office", "price": 2.5, "stock": 40,
       "thumbnail": "https://img.test/pen.png", "discountPercentage": 5.0}


@pytest.fixture
def supplier():
    return SupplierService(BASE)


async def test_a_known_product_comes_back_with_our_field_names(supplier, respx_mock):
    route = respx_mock.get(f"{BASE}/products/7").mock(return_value=httpx.Response(200, json=RAW))

    product = await supplier.get_by_id(7)

    assert product["title"] == "Pen"
    assert product["price"] == Decimal("2.5")
    assert product["stock"] == 40
    assert product["image_url"] == "https://img.test/pen.png"
    assert product["discount_percentage"] == 5.0
    assert route.calls.last.request.url.path == "/products/7"


async def test_an_unknown_product_is_none(supplier, respx_mock):
    respx_mock.get(f"{BASE}/products/7").mock(return_value=httpx.Response(404))

    assert await supplier.get_by_id(7) is None


@pytest.mark.parametrize("failure", [
    httpx.Response(500),
    httpx.Response(200, json={"id": 7}),
    httpx.Response(200, text="not json"),
], ids=["500", "a-field-is-missing", "not-json"])
async def test_a_supplier_that_does_not_help_is_a_supplier_error(supplier, respx_mock, failure):
    respx_mock.get(f"{BASE}/products/7").mock(return_value=failure)

    with pytest.raises(SupplierError):
        await supplier.get_by_id(7)


async def test_a_slow_supplier_is_a_supplier_error(supplier, respx_mock):
    respx_mock.get(f"{BASE}/products/7").mock(side_effect=httpx.ReadTimeout("too slow"))

    with pytest.raises(SupplierError):
        await supplier.get_by_id(7)
