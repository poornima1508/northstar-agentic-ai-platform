"""FastAPI authorization dependencies for Northstar Finance."""

from collections.abc import Callable

from fastapi import Depends, HTTPException, status

from backend.app.security.api_auth import get_current_user
from backend.app.security.rbac import (
    Permission,
    Role,
    has_permission,
)


def get_verified_roles(claims: dict) -> set[Role]:
    """Extract recognized roles from verified Keycloak JWT claims."""
    realm_access = claims.get("realm_access")

    if not isinstance(realm_access, dict):
        return set()

    raw_roles = realm_access.get("roles")

    if not isinstance(raw_roles, list):
        return set()

    recognized_roles = set()

    for role in raw_roles:
        if not isinstance(role, str):
            continue

        try:
            recognized_roles.add(Role(role))
        except ValueError:
            continue

    return recognized_roles


def require_api_permission(
    permission: Permission,
) -> Callable:
    """Create a FastAPI dependency enforcing an RBAC permission."""

    def check_permission(
        claims: dict = Depends(get_current_user),
    ) -> dict:
        roles = get_verified_roles(claims)

        if not any(
            has_permission(role, permission)
            for role in roles
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )

        return claims

    return check_permission
