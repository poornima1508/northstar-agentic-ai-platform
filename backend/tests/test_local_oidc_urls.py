"""Security tests for local Keycloak URL validation."""

import unittest

from backend.app.security.jwt_auth import JWTAuthenticator


class TestLocalOIDCURLs(unittest.TestCase):

    def test_localhost_http_allowed(self):
        authenticator = JWTAuthenticator(
            issuer="http://localhost:8081/realms/northstar-finance",
            audience="northstar-finance-api",
            jwks_url=(
                "http://localhost:8081/realms/northstar-finance/"
                "protocol/openid-connect/certs"
            ),
            allow_local_http=True,
        )
        self.assertEqual(
            authenticator.audience,
            "northstar-finance-api",
        )

    def test_external_http_rejected(self):
        with self.assertRaises(ValueError):
            JWTAuthenticator(
                issuer="http://identity.example.com/realms/finance",
                audience="northstar-finance-api",
                jwks_url="http://identity.example.com/certs",
            )

    def test_mixed_local_and_external_http_rejected(self):
        with self.assertRaises(ValueError):
            JWTAuthenticator(
                issuer="http://localhost:8081/realms/northstar-finance",
                audience="northstar-finance-api",
                jwks_url="http://identity.example.com/certs",
            )


if __name__ == "__main__":
    unittest.main()
