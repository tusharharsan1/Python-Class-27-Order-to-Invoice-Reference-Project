import uuid

from sqlalchemy import ForeignKey, String, Uuid, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, with_polymorphic

from app.core.ids import new_id
from lab.db import engine


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=new_id)
    email: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    __mapper_args__ = {"polymorphic_on": "kind", "polymorphic_identity": "user"}


class Customer(User):
    __tablename__ = "customer"
    id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    shipping_address: Mapped[str] = mapped_column(String(200))
    __mapper_args__ = {"polymorphic_identity": "customer"}


class Seller(User):
    __tablename__ = "seller"
    id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    shop_name: Mapped[str] = mapped_column(String(100))
    __mapper_args__ = {"polymorphic_identity": "seller"}


if __name__ == "__main__":
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(Customer(email="asha@shopnest.com", shipping_address="12 MG Road, Pune"))
        session.add(Seller(email="ravi@shopnest.com", shop_name="Ravi Watches"))
        session.commit()
        everyone = with_polymorphic(User, "*")  # ask for the columns of every kind in one query
        for user in session.scalars(select(everyone)):
            print(type(user).__name__, user.email)
