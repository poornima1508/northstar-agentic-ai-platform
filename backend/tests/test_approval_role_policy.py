"""Regression tests for approval role separation."""

import unittest

from backend.app.security.rbac import (
    Permission,
    Role,
    has_permission,
)


class ApprovalRolePolicyTests(unittest.TestCase):

    def test_only_finance_approver_can_approve(self):
        expected = {
            Role.FINANCE_ANALYST: False,
            Role.FINANCE_APPROVER: True,
            Role.FINANCE_ADMIN: False,
        }

        for role, allowed in expected.items():
            with self.subTest(role=role):
                self.assertEqual(
                    has_permission(role, Permission.APPROVE_ACTION),
                    allowed,
                )


if __name__ == "__main__":
    unittest.main()
