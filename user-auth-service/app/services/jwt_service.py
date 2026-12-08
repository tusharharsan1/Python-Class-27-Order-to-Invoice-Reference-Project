from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app.db.models import User


class JwtService:
    def __init__(self, expire_seconds: int, issuer: str, audience: str):
        # A new key pair every time the service starts, so tokens from before a restart stop working.
        # A real system keeps its keys in a safe place and changes them on a schedule.
        self.private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.key_id = str(uuid4())  # the name of this key: a new key pair gets a new name
        self.expire_seconds = expire_seconds
        self.issuer = issuer
        self.audience = audience

    def create_token(self, user: User) -> str:
        now = datetime.now(timezone.utc)
        claims = {
            "sub": str(user.id),
            "role": user.role.value,
            "iss": self.issuer,
            "aud": self.audience,
            "iat": now,
            "exp": now + timedelta(seconds=self.expire_seconds),
        }
        return jwt.encode(claims, self.private_key, algorithm="RS256", headers={"kid": self.key_id})

    def decode_token(self, token: str) -> dict:
        return jwt.decode(
            token,
            self.private_key.public_key(),
            algorithms=["RS256"],
            audience=self.audience,
            issuer=self.issuer,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )

    def public_jwk(self) -> dict:
        """The public key in the standard JSON form (a JWK). Anyone may read it. Nobody can sign with it."""
        jwk = jwt.algorithms.RSAAlgorithm.to_jwk(self.private_key.public_key(), as_dict=True)
        return {**jwk, "kid": self.key_id, "use": "sig", "alg": "RS256"}
