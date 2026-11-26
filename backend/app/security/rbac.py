"""Role-based authorization policy for Northstar Finance Intelligence."""

from enum import StrEnum


class Role(StrEnum):
    FINANCE_ANALYST = "finance_analyst"
    FINANCE_APPROVER = "finance_approver"
    FINANCE_ADMIN = "finance_admin"


class Permission(StrEnum):
    VIEW_INVOICE = "view_invoice"
    RUN_INVESTIGATION = "run_investigation"
    VIEW_AUDIT_HISTORY = "view_audit_history"
    APPROVE_ACTION = "approve_action"
    AUTHORIZE_FINANCIAL_ACTION = "authorize_financial_action"
    MANAGE_ROLES = "manage_roles"


ROLE_PERMISSIONS = {
    Role.FINANCE_ANALYST: frozenset({
        Permission.VIEW_INVOICE,
        Permission.RUN_INVESTIGATION,
        Permission.VIEW_AUDIT_HISTORY,
    }),
    Role.FINANCE_APPROVER: frozenset({
        Permission.VIEW_INVOICE,
        Permission.RUN_INVESTIGATION,
        Permission.VIEW_AUDIT_HISTORY,
        Permission.APPROVE_ACTION,
    }),
    Role.FINANCE_ADMIN: frozenset({
        Permission.VIEW_INVOICE,
        Permission.RUN_INVESTIGATION,
        Permission.VIEW_AUDIT_HISTORY,
        Permission.MANAGE_ROLES,
    }),
}


def has_permission(role: Role, permission: Permission) -> bool:
    """Return whether a recognized role grants the requested permission."""
    try:
        validated_role = Role(role)
        validated_permission = Permission(permission)
    except (ValueError, TypeError):
        return False

    return validated_permission in ROLE_PERMISSIONS[validated_role]


def require_permission(role: Role, permission: Permission) -> None:
    """Deny operations when the role lacks the required permission."""
    if not has_permission(role, permission):
        raise PermissionError(
            f"Permission denied: {permission}"
        )
