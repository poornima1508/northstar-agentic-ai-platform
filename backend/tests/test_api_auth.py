"""Tests for FastAPI Bearer-token authentication."""

import unittest
from unittest.mock import Mock

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.app.security.api_auth import (
    get_current_user,
    get_jwt_authenticator,
)
from backend.app.security.jwt_auth import AuthenticationError


class TestAPIAuthentication(unittest.TestCase):

    def setUp(self):
        self.app = FastAPI()

        @self.app.get("/protected")
        def protected(user: dict = Depends(get_current_user)):
            return {"subject": user["sub"]}

        self.authenticator = Mock()
        self.app.dependency_overrides[get_jwt_authenticator] = (
            lambda: self.authenticator
        )
        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()

    def test_missing_token_returns_401(self):
        response = self.client.get("/protected")

        self.assertEqual(response.status_code, 401)
        self.assertEqual(
            response.headers["www-authenticate"],
            "Bearer",
        )
        self.authenticator.verify_token.assert_not_called()

    def test_invalid_token_returns_401(self):
        self.authenticator.verify_token.side_effect = (
            AuthenticationError("Invalid token")
        )

        response = self.client.get(
            "/protected",
            headers={"Authorization": "Bearer invalid-token"},
        )

        self.assertEqual(response.status_code, 401)
        self.authenticator.verify_token.assert_called_once_with(
            "invalid-token"
        )

    def test_valid_token_returns_authenticated_subject(self):
        self.authenticator.verify_token.return_value = {
            "sub": "finance-user-001"
        }

        response = self.client.get(
            "/protected",
            headers={"Authorization": "Bearer valid-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"subject": "finance-user-001"},
        )
        self.authenticator.verify_token.assert_called_once_with(
            "valid-token"
        )

    def test_non_bearer_authorization_returns_401(self):
        response = self.client.get(
            "/protected",
            headers={"Authorization": "Basic abc123"},
        )

        self.assertEqual(response.status_code, 401)
        self.authenticator.verify_token.assert_not_called()


if __name__ == "__main__":
    unittest.main()
