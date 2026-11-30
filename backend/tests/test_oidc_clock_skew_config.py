"""Regression tests for environment-configured JWT clock skew."""

import os
import unittest

from unittest.mock import patch

from backend.app.security.api_auth import get_jwt_authenticator


class TestOIDCClockSkewConfiguration(unittest.TestCase):

    def setUp(self):
        self.settings = {
            "NORTHSTAR_OIDC_ISSUER": "https://identity.example.test/realms/northstar",
            "NORTHSTAR_OIDC_AUDIENCE": "northstar-finance-api",
            "NORTHSTAR_OIDC_JWKS_URL": "https://identity.example.test/jwks",
            "NORTHSTAR_OIDC_ALLOW_LOCAL_HTTP": "false",
        }
        self.environment = patch.dict(os.environ, self.settings, clear=True)
        self.environment.start()
        get_jwt_authenticator.cache_clear()

    def tearDown(self):
        get_jwt_authenticator.cache_clear()
        self.environment.stop()

    def test_default_clock_skew_is_zero(self):
        authenticator = get_jwt_authenticator()
        self.assertEqual(authenticator.clock_skew_seconds, 0)

    def test_explicit_two_second_clock_skew(self):
        os.environ["NORTHSTAR_OIDC_CLOCK_SKEW_SECONDS"] = "2"
        get_jwt_authenticator.cache_clear()
        authenticator = get_jwt_authenticator()
        self.assertEqual(authenticator.clock_skew_seconds, 2)

    def test_invalid_clock_skew_rejected(self):
        for value in ("-1", "6", "abc", "1.5"):
            with self.subTest(value=value):
                os.environ["NORTHSTAR_OIDC_CLOCK_SKEW_SECONDS"] = value
                get_jwt_authenticator.cache_clear()
                with self.assertRaises(ValueError):
                    get_jwt_authenticator()


if __name__ == "__main__":
    unittest.main()
