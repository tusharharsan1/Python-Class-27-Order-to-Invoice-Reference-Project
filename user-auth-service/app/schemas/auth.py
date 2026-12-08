from pydantic import BaseModel, EmailStr, Field, field_validator

from app.db.models import Role


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def needs_a_letter_and_a_number(cls, value: str) -> str:
        if not (any(c.isalpha() for c in value) and any(c.isdigit() for c in value)):
            raise ValueError("Password needs at least one letter and one number")
        return value


class UserOut(BaseModel):
    id: int
    email: str | None
    role: Role


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
