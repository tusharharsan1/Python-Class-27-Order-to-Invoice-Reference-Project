from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.schemas.product import ProductCreate


@pytest.mark.parametrize("price", ["0.01", "9.99", "10", "1234567.50"])
def test_a_price_with_up_to_two_decimals_is_accepted(price):
    assert ProductCreate(title="Pen", price=price, stock=1).price == Decimal(price)


@pytest.mark.parametrize("price", ["9.999", "9.995", "0.001"])
def test_a_price_with_more_than_two_decimals_is_refused(price):
    with pytest.raises(ValidationError):
        ProductCreate(title="Pen", price=price, stock=1)
