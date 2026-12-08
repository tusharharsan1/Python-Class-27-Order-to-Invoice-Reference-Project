import asyncio
import json
import subprocess
import sys
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import settings
from app.db.database import get_db
from app.main import app


@pytest.fixture(scope="session")
def test_database_url():
    """Once per run: an empty test database, with the tables made by our own migrations."""
    real = make_url(settings.database_url)
    name = f"{real.database}_test"  # userauthservice becomes userauthservice_test: it can never be the real name
    server = URL.create(real.drivername, real.username, real.password, real.host, real.port)  # no database: it may not exist yet

    async def make_database():
        admin = create_async_engine(server, isolation_level="AUTOCOMMIT")
        async with admin.connect() as connection:
            await connection.execute(text(f"DROP DATABASE IF EXISTS {name}"))
            await connection.execute(text(f"CREATE DATABASE {name}"))
        await admin.dispose()

    asyncio.run(make_database())
    subprocess.run([sys.executable, "-m", "alembic", "-x", f"db={name}", "upgrade", "head"], check=True)
    return real.set(database=name)


@pytest.fixture
async def engine(test_database_url):
    """For each test: a connection to the test database, with every user deleted."""
    engine = create_async_engine(test_database_url, poolclass=NullPool)
    async with engine.begin() as connection:
        database = (await connection.execute(text("SELECT DATABASE()"))).scalar_one()
        assert database.endswith("_test"), f"this test deletes every row, so it must run on a test database, not on {database}"
        await connection.execute(text("DELETE FROM users"))
    yield engine
    await engine.dispose()


class FakeProducer:
    """Stands in for Kafka. The tests need no broker: they look at what the service wanted to send."""

    def __init__(self):
        self.sent = []

    async def send(self, topic, key, value):
        self.sent.append((topic, key, json.loads(value)))
        answer = asyncio.get_running_loop().create_future()
        answer.set_result(SimpleNamespace(partition=0, offset=len(self.sent) - 1))
        return answer


@pytest.fixture
def kafka():
    return FakeProducer()


@pytest.fixture
async def client(engine, kafka):
    """The auth service, called in the same process, with a real MySQL under it. The address is the one that Google knows."""
    app.state.producer = kafka
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def get_test_db():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:8001") as client:
        yield client
    app.dependency_overrides.clear()
