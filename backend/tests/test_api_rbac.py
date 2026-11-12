"""Tests for authenticated role-based API authorization."""

import unittest

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from backend.app.security.api_auth import get_current_user
from backend.app.security.api_rbac import (
    get_verified_roles,
    require_api_permission,
)
from backend.app.security.rbac import Permission, Role


class TestAPIRBAC(unittest.TestCase):

    def setUp(self):
        self.app = FastAPI()

        @self.app.get("/invoices")
        def view_invoices(
            claims: dict = Depends(
                require_api_permission(Permission.VIEW_INVOICE)
            ),
        ):
            return {"subject": claims["sub"]}

        @self.app.post("/approve")
        def approve(
            claims: dict = Depends(
                require_api_permission(Permission.APPROVE_ACTION)
            ),
        ):
            return {"subject": claims["sub"]}

        self.client = TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.app.dependency_overrides.clear()

    def authenticate_as(self, roles):
        """Simulate claims returned by the verified-token dependency."""
        self.app.dependency_overrides[get_current_user] = lambda: {
            "sub": "finance-user-001",
            "realm_access": {"roles": roles},
        }

    def test_analyst_can_view_invoice(self):
        self.authenticate_as(["finance_analyst"])
        response = self.client.get("/invoices")
        self.assertEqual(response.status_code, 200)

    def test_analyst_cannot_approve(self):
        self.authenticate_as(["finance_analyst"])
        response = self.client.post("/approve")
        self.assertEqual(response.status_code, 403)

    def test_approver_can_approve(self):
        self.authenticate_as(["finance_approver"])
        response = self.client.post("/approve")
        self.assertEqual(response.status_code, 200)

    def test_admin_cannot_approve(self):
        self.authenticate_as(["finance_admin"])
        response = self.client.post("/approve")
        self.assertEqual(response.status_code, 403)

    def test_unknown_role_is_denied(self):
        self.authenticate_as(["unknown_role"])
        response = self.client.get("/invoices")
        self.assertEqual(response.status_code, 403)

    def test_missing_roles_are_denied(self):
        self.authenticate_as([])
        response = self.client.get("/invoices")
        self.assertEqual(response.status_code, 403)

    def test_malformed_role_claim_is_denied(self):
        roles = get_verified_roles({
            "realm_access": {"roles": "finance_admin"}
        })
        self.assertEqual(roles, set())

    def test_recognized_role_extraction(self):
        roles = get_verified_roles({
            "realm_access": {
                "roles": ["finance_analyst", "unknown_role"]
            }
        })
        self.assertEqual(roles, {Role.FINANCE_ANALYST})


if __name__ == "__main__":
    unittest.main()
