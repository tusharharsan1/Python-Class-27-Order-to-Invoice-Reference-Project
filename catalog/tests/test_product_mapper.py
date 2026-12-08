from decimal import Decimal

import pytest

from app.core.ids import new_id
from app.db.models import Category, Product
from app.services import product_mapper


def make_product(stock=20, category=None):
    return Product(id=new_id(), title="Lip Gloss", price=Decimal("5.00"), stock=stock, category=category)


def test_to_dict_copies_the_fields():
    # Arrange
    product = make_product(category=Category(name="beauty"))
    # Act
    result = product_mapper.to_dict(product)
    # Assert
    assert result["title"] == "Lip Gloss"
    assert result["category"] == "beauty"


def test_to_dict_without_a_category():
    result = product_mapper.to_dict(make_product())
    assert result["category"] is None


@pytest.mark.parametrize("stock, expected", [(0, True), (9, True), (10, True), (11, False)])
def test_low_stock_boundary(stock, expected):
    result = product_mapper.to_dict(make_product(stock=stock))
    assert result["low_stock"] is expected

