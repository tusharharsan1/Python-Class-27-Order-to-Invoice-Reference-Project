import uuid

from sqlalchemy import String, Uuid, select
from sqlalchemy.ext.declarative import AbstractConcreteBase
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.core.ids import new_id
from lab.db import engine


class Base(DeclarativeBase):
    pass


class User(AbstractConcreteBase, Base):
    pass


class Customer(User):
    __tablename__ = "customer"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(100))
    shipping_address: Mapped[str] = mapped_column(String(200))
    __mapper_args__ = {"polymorphic_identity": "customer", "concrete": True}


class Seller(User):
    __tablename__ = "seller"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(100))
    shop_name: Mapped[str] = mapped_column(String(100))
    __mapper_args__ = {"polymorphic_identity": "seller", "concrete": True}


if __name__ == "__main__":
    Base.registry.configure()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Customer(email="asha@shopnest.com", shipping_address="12 MG Road, Pune"))
        session.add(Seller(email="ravi@shopnest.com", shop_name="Ravi Watches"))
        session.commit()
        for user in session.scalars(select(User)):  # asking for User reads both tables
            print(type(user).__name__, user.email)
