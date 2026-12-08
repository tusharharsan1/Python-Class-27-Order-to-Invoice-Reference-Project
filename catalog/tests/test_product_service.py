from decimal import Decimal
from uuid import uuid4

import pytest

from app.core.errors import ProductNotFoundError
from app.db.models import Category, Product
from app.repositories.category_repository import CategoryRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate
from app.services.product_cache import ProductCache
from app.services.product_service import ProductService


@pytest.fixture
def repo(mocker):
    return mocker.create_autospec(ProductRepository, instance=True)


@pytest.fixture
def categories(mocker):
    return mocker.create_autospec(CategoryRepository, instance=True)


@pytest.fixture
def cache(mocker):
    cache = mocker.create_autospec(ProductCache, instance=True)
    cache.get.return_value = None
    return cache


@pytest.fixture
def service(repo, categories, cache):
    return ProductService(repo, categories, cache)


async def test_get_by_id_unknown_raises_not_found(service, repo):
    repo.get_by_id.return_value = None

    with pytest.raises(ProductNotFoundError):
        await service.get_by_id(uuid4())


async def test_create_with_a_category_asks_the_category_helper(service, repo, categories):
    beauty = Category(name="beauty")
    categories.get_or_create.return_value = beauty
    data = ProductCreate(title="Lip Gloss", price=Decimal("5.00"), stock=3, category="beauty")

    result = await service.create(data)

    categories.get_or_create.assert_awaited_once_with("beauty")
    saved = repo.add.await_args.args[0]
    assert saved.title == "Lip Gloss"
    assert saved.category is beauty
    assert result["category"] == "beauty"


async def test_create_without_a_category_never_asks_the_category_helper(service, repo, categories):
    data = ProductCreate(title="Lip Gloss", price=Decimal("5.00"), stock=3)

    await service.create(data)

    categories.get_or_create.assert_not_awaited()
    assert repo.add.await_args.args[0].category is None


async def test_a_hit_never_asks_mysql(service, repo, cache):
    cache.get.return_value = {"title": "Lip Gloss"}

    assert await service.get_by_id(uuid4()) == {"title": "Lip Gloss"}
    repo.get_by_id.assert_not_awaited()


async def test_the_key_is_deleted_after_the_save_and_not_before(service, repo, cache):
    steps = []
    repo.get_by_id.return_value = Product(id=uuid4(), title="Lip Gloss", price=Decimal("5.00"), stock=3)
    repo.add.side_effect = lambda product: steps.append("saved in MySQL")
    cache.delete.side_effect = lambda product_id: steps.append("deleted in Redis")

    result = await service.update(uuid4(), ProductUpdate(price=Decimal("7.77")))

    assert result["price"] == Decimal("7.77") and result["stock"] == 3
    assert steps == ["saved in MySQL", "deleted in Redis"]


async def test_changing_a_product_that_does_not_exist_is_not_found(service, repo, cache):
    repo.get_by_id.return_value = None

    with pytest.raises(ProductNotFoundError):
        await service.update(uuid4(), ProductUpdate(stock=1))
    cache.delete.assert_not_awaited()
