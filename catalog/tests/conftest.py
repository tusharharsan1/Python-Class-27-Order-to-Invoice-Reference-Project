import subprocess
import sys

import fakeredis
import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.core.security import current_user
from app.db.database import get_db
from app.main import app


@pytest.fixture(scope="session")
def test_database_url():
    """Once per run: an empty test database, with the tables made by our own migrations."""
    real = make_url(settings.database_url)
    name = f"{real.database}_test"  # shopnest becomes shopnest_test: it can never be the real name
    admin = create_engine(URL.create("mysql+pymysql", real.username, real.password, real.host, real.port))  # no database: it may not exist yet
    with admin.begin() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {name}"))
        connection.execute(text(f"CREATE DATABASE {name}"))
    admin.dispose()
    subprocess.run([sys.executable, "-m", "alembic", "-x", f"db={name}", "upgrade", "head"], check=True)
    return real.set(database=name)


@pytest.fixture
async def engine(test_database_url):
    """For each test: a connection to the test database, with every row deleted."""
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    async with engine.begin() as connection:
        database = (await connection.execute(text("SELECT DATABASE()"))).scalar_one()
        assert database.endswith("_test"), f"this test deletes every row, so it must run on a test database, not on {database}"
        await connection.execute(text("DELETE FROM orders"))
        await connection.execute(text("DELETE FROM product"))
        await connection.execute(text("DELETE FROM category"))
    yield engine
    await engine.dispose()


@pytest.fixture
async def redis():
    """A Redis inside the test: real commands and real answers, but no server and no port."""
    redis = fakeredis.FakeAsyncRedis(decode_responses=True)
    yield redis
    await redis.aclose()


@pytest.fixture
async def client(engine, redis):
    """The shop, called in the same process (no port), with a real MySQL under it."""
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def get_test_db():
        async with sessions() as session:
            yield session

    app.state.redis = redis
    app.dependency_overrides[get_db] = get_test_db
    app.dependency_overrides[current_user] = lambda: {"email": "admin@shopnest.test", "role": "ADMIN"}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()
