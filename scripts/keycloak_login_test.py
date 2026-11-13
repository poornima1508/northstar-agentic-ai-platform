"""Local-only Keycloak authorization-code PKCE integration test."""

import base64
import hashlib
import secrets
from urllib.parse import urlencode

ISSUER = "http://localhost:8081/realms/northstar-finance"
CLIENT_ID = "northstar-finance-api"
REDIRECT_URI = "http://127.0.0.1:8765/callback"

code_verifier = secrets.token_urlsafe(64)
code_challenge = base64.urlsafe_b64encode(
    hashlib.sha256(code_verifier.encode("ascii")).digest()
).rstrip(b"=").decode("ascii")

state = secrets.token_urlsafe(32)

authorization_url = (
    f"{ISSUER}/protocol/openid-connect/auth?"
    + urlencode({
        "client_id": CLIENT_ID,
        "response_type": "code",
        "scope": "openid",
        "redirect_uri": REDIRECT_URI,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    })
)

print("PASS: PKCE authorization request prepared.")
print("PASS: Random state and code verifier generated.")
print("Next: Configure the local callback receiver.")

from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit, parse_qs

class LoginCallbackHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        """Do not log callback URLs containing authorization codes."""
        pass

    def do_GET(self):
        parsed = urlsplit(self.path)

        if parsed.path != "/callback":
            self.send_error(404)
            return

        params = parse_qs(parsed.query)

        if params.get("state", [None])[0] != state:
            self.send_error(400, "Invalid login state")
            return

        if "error" in params:
            self.send_error(400, "Keycloak login was not completed")
            return

        code = params.get("code", [None])[0]

        if not code:
            self.send_error(400, "Missing authorization code")
            return

        self.server.authorization_code = code

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(
            b"Keycloak login callback received. You may close this tab."
        )

print("PASS: Local callback receiver defined.")

def run_callback_server():
    """Listen locally for one Keycloak authorization callback."""
    server = HTTPServer(("127.0.0.1", 8765), LoginCallbackHandler)
    server.timeout = 120
    server.authorization_code = None

    print("PASS: Callback server listening on 127.0.0.1:8765.")
    print("Waiting for one Keycloak login callback (up to 120 seconds).")

    try:
        server.handle_request()
    finally:
        server.server_close()

    if not server.authorization_code:
        raise RuntimeError("No valid authorization callback received.")

    print("PASS: Keycloak authorization callback received.")
    return server.authorization_code

def main():
    """Open Keycloak login and receive the authorization callback."""
    import webbrowser

    import threading

    print("Preparing Keycloak login...")

    def open_login_page():
        webbrowser.open(authorization_url)

    threading.Timer(0.5, open_login_page).start()

    authorization_code = run_callback_server()

    if not authorization_code:
        raise RuntimeError("Authorization code was not received.")

    print("PASS: Browser login and PKCE callback completed.")

    import urllib.parse
    import urllib.request

    token_url = f"{ISSUER}/protocol/openid-connect/token"

    payload = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": CLIENT_ID,
        "code": authorization_code,
        "redirect_uri": REDIRECT_URI,
        "code_verifier": code_verifier,
    }).encode("utf-8")

    request = urllib.request.Request(
        token_url,
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )

    with urllib.request.urlopen(request, timeout=10) as response:
        import json
        token_response = json.load(response)

    access_token = token_response.get("access_token")

    if not access_token:
        raise RuntimeError("Keycloak did not return an access token.")

    print("PASS: Keycloak issued an access token.")
    print("PASS: Authorization code exchanged using PKCE.")
    from backend.app.security.jwt_auth import JWTAuthenticator

    authenticator = JWTAuthenticator(
        issuer=ISSUER,
        audience=CLIENT_ID,
        jwks_url=(
            f"{ISSUER}/protocol/openid-connect/certs"
        ),
        allow_local_http=True,
    )

    claims = authenticator.verify_token(access_token)

    print("PASS: Real Keycloak JWT signature verified.")
    print("PASS: Token issuer, audience, and expiration verified.")

    realm_access = claims.get("realm_access", {})
    roles = (
        realm_access.get("roles", [])
        if isinstance(realm_access, dict)
        else []
    )

    if "finance_analyst" not in roles:
        raise RuntimeError("Expected finance_analyst role not found.")

    print("PASS: Finance analyst role verified.")
    print("PASS: Real Keycloak authentication test completed.")

    # Test the protected Finance API with the real Keycloak access token.
    import os
    from unittest.mock import patch
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from backend.app.security.api_auth import get_jwt_authenticator

    settings = {
        "NORTHSTAR_OIDC_ISSUER": ISSUER,
        "NORTHSTAR_OIDC_AUDIENCE": CLIENT_ID,
        "NORTHSTAR_OIDC_JWKS_URL": f"{ISSUER}/protocol/openid-connect/certs",
        "NORTHSTAR_OIDC_ALLOW_LOCAL_HTTP": "true",
    }

    with patch.dict(os.environ, settings):
        get_jwt_authenticator.cache_clear()
        try:
            with TestClient(app) as client:
                response = client.get(
                    "/api/v1/invoices/INV-10482/evaluation",
                    headers={"Authorization": f"Bearer {access_token}"},
                )
        finally:
            get_jwt_authenticator.cache_clear()

    print("Real-token API HTTP status:", response.status_code)

    if response.status_code != 200:
        raise RuntimeError(
            f"Real Keycloak token API test failed: HTTP {response.status_code}"
        )

    print("PASS: Finance API accepted the real Keycloak access token.")
    print("PASS: Real finance analyst authorized to view invoice.")



if __name__ == "__main__":
    main()
