"""Unit tests for JWT authentication."""

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from backend.app.security.jwt_auth import (
    AuthenticationError,
    JWTAuthenticator,
)


class TestJWTAuthentication(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.private_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        cls.public_key = cls.private_key.public_key()
        cls.issuer = "https://identity.example.test/realms/northstar"
        cls.audience = "northstar-finance-api"

    def setUp(self):
        self.authenticator = JWTAuthenticator(
            issuer=self.issuer,
            audience=self.audience,
            jwks_url="https://identity.example.test/jwks",
        )
        self.authenticator.jwks_client.get_signing_key_from_jwt = Mock(
            return_value=Mock(key=self.public_key)
        )

    def make_token(self, overrides=None, remove=None, key=None):
        now = datetime.now(timezone.utc)

        claims = {
            "sub": "finance-user-001",
            "iss": self.issuer,
            "aud": self.audience,
            "iat": now,
            "exp": now + timedelta(minutes=10),
        }

        claims.update(overrides or {})

        for claim in remove or []:
            claims.pop(claim, None)

        return jwt.encode(
            claims,
            key if key is not None else self.private_key,
            algorithm="RS256",
        )

    def test_valid_token(self):
        claims = self.authenticator.verify_token(self.make_token())
        self.assertEqual(claims["sub"], "finance-user-001")

    def test_future_issued_token_rejected(self):
        token = self.make_token({
            "iat": datetime.now(timezone.utc) + timedelta(seconds=1)
        })
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_far_future_issued_token_rejected(self):
        token = self.make_token({
            "iat": datetime.now(timezone.utc) + timedelta(seconds=60)
        })
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_bounded_clock_skew_accepts_small_future_iat(self):
        authenticator = JWTAuthenticator(
            issuer=self.issuer,
            audience=self.audience,
            jwks_url="https://identity.example.test/jwks",
            clock_skew_seconds=2,
        )
        authenticator.jwks_client.get_signing_key_from_jwt = Mock(
            return_value=Mock(key=self.public_key)
        )
        token = self.make_token({
            "iat": datetime.now(timezone.utc) + timedelta(seconds=1)
        })
        claims = authenticator.verify_token(token)
        self.assertEqual(claims["sub"], "finance-user-001")

    def test_bounded_clock_skew_rejects_far_future_iat(self):
        authenticator = JWTAuthenticator(
            issuer=self.issuer,
            audience=self.audience,
            jwks_url="https://identity.example.test/jwks",
            clock_skew_seconds=2,
        )
        authenticator.jwks_client.get_signing_key_from_jwt = Mock(
            return_value=Mock(key=self.public_key)
        )
        token = self.make_token({
            "iat": datetime.now(timezone.utc) + timedelta(seconds=60)
        })
        with self.assertRaises(AuthenticationError):
            authenticator.verify_token(token)

    def test_expired_token_rejected(self):
        token = self.make_token({
            "exp": datetime.now(timezone.utc) - timedelta(minutes=1)
        })
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_wrong_issuer_rejected(self):
        token = self.make_token({"iss": "https://wrong.example.test"})
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_wrong_audience_rejected(self):
        token = self.make_token({"aud": "another-api"})
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_missing_subject_rejected(self):
        token = self.make_token(remove=["sub"])
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_missing_expiration_rejected(self):
        token = self.make_token(remove=["exp"])
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_invalid_signature_rejected(self):
        other_key = rsa.generate_private_key(
            public_exponent=65537,
            key_size=2048,
        )
        token = self.make_token(key=other_key)
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token(token)

    def test_missing_token_rejected(self):
        with self.assertRaises(AuthenticationError):
            self.authenticator.verify_token("")

    def test_missing_configuration_rejected(self):
        with self.assertRaises(ValueError):
            JWTAuthenticator("", self.audience, "https://example.test/jwks")

    def test_insecure_issuer_rejected(self):
        with self.assertRaises(ValueError):
            JWTAuthenticator(
                "http://identity.example.test",
                self.audience,
                "https://example.test/jwks",
            )

    def test_insecure_jwks_url_rejected(self):
        with self.assertRaises(ValueError):
            JWTAuthenticator(
                self.issuer,
                self.audience,
                "http://example.test/jwks",
            )


if __name__ == "__main__":
    unittest.main()
