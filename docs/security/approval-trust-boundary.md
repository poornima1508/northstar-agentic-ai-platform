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

## Security requirements before production deployment

The approval decision workflow must satisfy these requirements:

1. The API must verify the user's signed JWT and required approval role.
2. The approver identity must come from verified authentication claims, not request-body input.
3. The database account used for ordinary API operations must not have direct approval UPDATE or DELETE privileges.
4. Any privileged approval execution mechanism must have narrowly scoped permissions.
5. The requester must not approve or reject their own request.
6. An approval decision and its audit event must commit or roll back together.
7. Completed approval decisions must remain immutable.
8. Audit events must not be treated as tamper-proof while application credentials can insert arbitrary records.
9. Database role provisioning and effective privileges must be tested before deployment.
10. Experimental migration 008 must not be granted to application roles until its caller-identity trust model is explicitly resolved.

## Current verification status

- Approval API regression tests: 18 passed.
- Restricted API UPDATE and DELETE privileges: denied in the isolated test database.
- Restricted API role switching: denied for tested privileged roles.
- Audit UPDATE and DELETE privileges: denied for the restricted API account.
- Direct audit INSERT: currently allowed and requires further security design.
- Migration 008: experimental and not deployed.
- Migration 009: SQL tested successfully inside a rolled-back transaction; not deployed.

These checks establish a development security baseline, not a production security certification.
