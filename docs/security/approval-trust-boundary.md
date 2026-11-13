# Northstar Finance — Approval Trust Boundary

Status: Experimental. Not approved for production deployment.

## Authentication and authorization

1. FastAPI verifies the Keycloak JWT signature, issuer, audience,
   expiration, and subject.
2. FastAPI checks the APPROVE_ACTION permission against verified roles.
3. FastAPI derives the approver identity from the verified JWT subject.
4. The approval service enforces separation of duties.
5. PostgreSQL records the decision and audit event atomically.

## Database trust boundary

The database cannot independently authenticate the HTTP user's JWT
from a caller-supplied decided_by parameter.

A SECURITY DEFINER function accepting decided_by must therefore
trust the calling application. A compromised database credential
could allow identity spoofing if EXECUTE permission is granted.

## Required safeguards before deployment

- Use a dedicated, restricted database login.
- Restrict database network access and protect credentials.
- Use a non-superuser SECURITY DEFINER function owner.
- Revoke PUBLIC execution privileges.
- Prevent untrusted clients from invoking the privileged function.
- Test unauthorized calls, separation of duties, and audit rollback.
- Do not grant EXECUTE on migration 008 until the trust model
  and remaining security risks have been reviewed.

Migration 008 remains experimental and must not be deployed.
