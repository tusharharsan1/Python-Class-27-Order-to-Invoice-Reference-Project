from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter, ValidationError


class CustomerOut(BaseModel):
    kind: Literal["customer"]
    email: str
    shipping_address: str


class SellerOut(BaseModel):
    kind: Literal["seller"]
    email: str
    shop_name: str


UserOut = Annotated[CustomerOut | SellerOut, Field(discriminator="kind")]
users = TypeAdapter(list[UserOut])

rows = [
    {"kind": "customer", "email": "asha@shopnest.com", "shipping_address": "12 MG Road, Pune"},
    {"kind": "seller", "email": "ravi@shopnest.com", "shop_name": "Ravi Watches"},
]
for user in users.validate_python(rows):
    print(type(user).__name__, user.email)

for bad in ({"kind": "admin", "email": "x@shopnest.com"},
            {"kind": "customer", "email": "asha@shopnest.com"}):
    try:
        users.validate_python([bad])
    except ValidationError as error:
        print("\n", bad)
        print(" ->", error.errors()[0]["loc"], "|", error.errors()[0]["msg"], "|", len(error.errors()), "error(s)")

# the same two rows without a discriminator: Pydantic tries each class and reports every failure
plain = TypeAdapter(list[CustomerOut | SellerOut])
try:
    plain.validate_python([{"kind": "customer", "email": "asha@shopnest.com"}])
except ValidationError as error:
    print("\nwithout a discriminator:", len(error.errors()), "errors:")
    for e in error.errors():
        print("  ", e["loc"], "|", e["msg"])
