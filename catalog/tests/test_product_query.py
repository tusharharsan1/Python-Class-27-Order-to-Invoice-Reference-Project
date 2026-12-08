import pytest
from pydantic import ValidationError

from app.schemas.product import ProductQuery


@pytest.mark.parametrize("size", [1, 10, 100])
def test_size_inside_the_limits(size):
    assert ProductQuery(size=size).size == size


@pytest.mark.parametrize("size", [0, 101, -1])
def test_size_outside_the_limits(size):
    with pytest.raises(ValidationError):
        ProductQuery(size=size)


def test_page_cannot_be_negative():
    with pytest.raises(ValidationError):
        ProductQuery(page=-1)
