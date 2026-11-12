"""Tests for Northstar Finance role-based authorization."""

import unittest

from backend.app.security.rbac import (
    Permission,
    Role,
    has_permission,
    require_permission,
)


class TestRBAC(unittest.TestCase):

    def test_analyst_can_view_invoice(self):
        self.assertTrue(
            has_permission(Role.FINANCE_ANALYST, Permission.VIEW_INVOICE)
        )

    def test_analyst_can_run_investigation(self):
        self.assertTrue(
            has_permission(Role.FINANCE_ANALYST, Permission.RUN_INVESTIGATION)
        )

    def test_analyst_cannot_approve(self):
        self.assertFalse(
            has_permission(Role.FINANCE_ANALYST, Permission.APPROVE_ACTION)
        )

    def test_approver_can_approve(self):
        self.assertTrue(
            has_permission(Role.FINANCE_APPROVER, Permission.APPROVE_ACTION)
        )

    def test_approver_cannot_manage_roles(self):
        self.assertFalse(
            has_permission(Role.FINANCE_APPROVER, Permission.MANAGE_ROLES)
        )

    def test_admin_can_manage_roles(self):
        self.assertTrue(
            has_permission(Role.FINANCE_ADMIN, Permission.MANAGE_ROLES)
        )

    def test_admin_cannot_approve(self):
        self.assertFalse(
            has_permission(Role.FINANCE_ADMIN, Permission.APPROVE_ACTION)
        )

    def test_unknown_role_is_denied(self):
        self.assertFalse(
            has_permission("unknown_role", Permission.VIEW_INVOICE)
        )

    def test_unknown_permission_is_denied(self):
        self.assertFalse(
            has_permission(Role.FINANCE_ADMIN, "delete_all_invoices")
        )

    def test_require_permission_allows_authorized_action(self):
        require_permission(
            Role.FINANCE_APPROVER,
            Permission.APPROVE_ACTION,
        )

    def test_require_permission_rejects_unauthorized_action(self):
        with self.assertRaises(PermissionError):
            require_permission(
                Role.FINANCE_ANALYST,
                Permission.APPROVE_ACTION,
            )


if __name__ == "__main__":
    unittest.main()
