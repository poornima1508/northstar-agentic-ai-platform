"""JWT verification for Northstar Finance Intelligence."""

import jwt
from jwt import PyJWKClient
from urllib.parse import urlsplit
from jwt.exceptions import PyJWTError


class AuthenticationError(Exception):
    """Raised when an access token cannot be authenticated."""


class JWTAuthenticator:
    """Verify RS256 access tokens against trusted identity-provider keys."""

    def __init__(
        self,
        issuer: str,
        audience: str,
        jwks_url: str,
        allow_local_http: bool = False,
        clock_skew_seconds: int = 0,
    ):
        if not all(
            isinstance(value, str) and value.strip()
            for value in (issuer, audience, jwks_url)
        ):
            raise ValueError(
                "Issuer, audience, and JWKS URL must be configured."
            )

        if type(allow_local_http) is not bool:
            raise ValueError("allow_local_http must be a boolean.")
        if type(clock_skew_seconds) is not int or not 0 <= clock_skew_seconds <= 5:
            raise ValueError("clock_skew_seconds must be an integer from 0 to 5.")

        for label, url in (("Issuer", issuer), ("JWKS URL", jwks_url)):
            try:
                parsed = urlsplit(url)
                hostname = parsed.hostname
                port = parsed.port
            except ValueError as exc:
                raise ValueError(f"{label} has an invalid URL.") from exc

            if (
                not hostname
                or parsed.username is not None
                or parsed.password is not None
                or parsed.fragment
                or any(char.isspace() for char in url)
            ):
                raise ValueError(f"{label} has an invalid URL.")

            if parsed.scheme == "https":
                continue

            if (
                parsed.scheme == "http"
                and allow_local_http
                and hostname in {"localhost", "127.0.0.1", "::1"}
            ):
                continue

            raise ValueError(
                f"{label} must use HTTPS unless local HTTP is explicitly allowed."
            )

        self.issuer = issuer
        self.audience = audience
        self.clock_skew_seconds = clock_skew_seconds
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
                leeway=self.clock_skew_seconds,
            )

        except (PyJWTError, ValueError) as exc:
            raise AuthenticationError(
                "Invalid or expired access token."
            ) from exc

        if not isinstance(claims.get("sub"), str) or not claims["sub"].strip():
            raise AuthenticationError("Invalid token subject.")

        return claims
