"""Regression test for invalid Keycloak bearer tokens."""

import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.security.api_auth import get_jwt_authenticator


class TestKeycloakInvalidToken(unittest.TestCase):

    def test_invalid_token_returns_401(self):
        settings = {
            "NORTHSTAR_OIDC_ISSUER": "https://keycloak.example.test/realms/northstar-finance",
            "NORTHSTAR_OIDC_AUDIENCE": "northstar-finance-api",
            "NORTHSTAR_OIDC_JWKS_URL": "https://keycloak.example.test/realms/northstar-finance/protocol/openid-connect/certs",
            "NORTHSTAR_OIDC_ALLOW_LOCAL_HTTP": "false",
        }

        with patch.dict(os.environ, settings):
            get_jwt_authenticator.cache_clear()

            try:
                with TestClient(app) as client:
                    response = client.get(
                        "/api/v1/invoices/INV-10482/evaluation",
                        headers={
                            "Authorization": "Bearer invalid-token-for-security-test"
                        },
                    )

                self.assertEqual(response.status_code, 401)
                self.assertEqual(
                    response.json()["detail"],
                    "Invalid or expired access token",
                )

            finally:
                get_jwt_authenticator.cache_clear()


if __name__ == "__main__":
    unittest.main()
