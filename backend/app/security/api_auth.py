"""FastAPI authentication dependency for protected finance endpoints."""

import os
from functools import lru_cache

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from backend.app.security.jwt_auth import (
    AuthenticationError,
    JWTAuthenticator,
)


bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def get_jwt_authenticator() -> JWTAuthenticator:
    """Load trusted identity-provider settings; fail if unconfigured."""
    issuer = os.environ.get("NORTHSTAR_OIDC_ISSUER", "")
    audience = os.environ.get("NORTHSTAR_OIDC_AUDIENCE", "")
    jwks_url = os.environ.get("NORTHSTAR_OIDC_JWKS_URL", "")
    allow_local_http = (
        os.environ.get("NORTHSTAR_OIDC_ALLOW_LOCAL_HTTP", "") == "true"
    )

    return JWTAuthenticator(
        issuer=issuer,
        audience=audience,
        jwks_url=jwks_url,
        allow_local_http=allow_local_http,
    )


def require_bearer_credentials(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> HTTPAuthorizationCredentials:
    """Reject missing or unsupported credentials before JWT setup."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(
        require_bearer_credentials
    ),
    authenticator: JWTAuthenticator = Depends(get_jwt_authenticator),
) -> dict:
    """Return verified token claims or reject the request."""
    try:
        return authenticator.verify_token(credentials.credentials)
    except AuthenticationError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
            headers={"WWW-Authenticate": "Bearer"},
        )
