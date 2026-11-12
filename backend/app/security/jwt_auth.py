"""JWT verification for Northstar Finance Intelligence."""

import jwt
from jwt import PyJWKClient
from jwt.exceptions import PyJWTError


class AuthenticationError(Exception):
    """Raised when an access token cannot be authenticated."""


class JWTAuthenticator:
    """Verify RS256 access tokens against trusted identity-provider keys."""

    def __init__(self, issuer: str, audience: str, jwks_url: str):
        if not all(
            isinstance(value, str) and value.strip()
            for value in (issuer, audience, jwks_url)
        ):
            raise ValueError(
                "Issuer, audience, and JWKS URL must be configured."
            )

        if not issuer.startswith("https://"):
            raise ValueError("Issuer must use HTTPS.")

        if not jwks_url.startswith("https://"):
            raise ValueError("JWKS URL must use HTTPS.")

        self.issuer = issuer
        self.audience = audience
        self.jwks_client = PyJWKClient(jwks_url)

    def verify_token(self, token: str) -> dict:
        """Validate a signed token and return verified claims."""
        if not isinstance(token, str) or not token.strip():
            raise AuthenticationError("Missing access token.")

        try:
            signing_key = self.jwks_client.get_signing_key_from_jwt(
                token
            )

            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
                options={
                    "require": [
                        "exp",
                        "iat",
                        "iss",
                        "aud",
                        "sub",
                    ]
                },
                leeway=0,
            )

        except (PyJWTError, ValueError) as exc:
            raise AuthenticationError(
                "Invalid or expired access token."
            ) from exc

        if not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
            raise AuthenticationError("Invalid token subject.")

        return claims
