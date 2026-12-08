from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import settings

server = make_url(settings.database_url).set(drivername="mysql+pymysql", database=None)
with create_engine(server).begin() as connection:
    connection.execute(text("CREATE DATABASE IF NOT EXISTS inheritance_lab"))
engine = create_engine(server.set(database="inheritance_lab"), echo=True)  # echo=True prints every SQL statement
