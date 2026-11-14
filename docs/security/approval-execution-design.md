# Secure Approval Execution Design

Status: DESIGN ONLY - NOT IMPLEMENTED OR DEPLOYED

## Identity and authorization

- Authenticate requests using verified Keycloak JWTs.
- Require the finance_approver role and APPROVE_ACTION permission.
- Derive approver identity from the verified JWT subject.
- Never trust client-supplied approver identities or roles.

## Database privilege separation

- Keep northstar_api_login restricted to approved application operations.
- Do not grant direct approval UPDATE permissions to northstar_api_login.
- Do not grant EXECUTE on experimental migration 008.
- Use a separately isolated approval execution component with dedicated credentials.
- Do not expose privileged credentials to general API or agent execution paths.
- Do not allow untrusted callers to submit arbitrary SQL to the privileged component.

## Decision transaction

- Validate the approval ID, decision status, and reason.
- Lock the target approval request.
- Require the request to remain pending.
- Reject self-approval and self-rejection.
- Update only permitted decision fields.
- Insert the corresponding audit event in the same transaction.
- Roll back both operations if either fails.

## Security verification required before deployment

- Verify authentication and authorization cannot be bypassed.
- Verify untrusted callers cannot impersonate approvers.
- Verify the general API database role cannot update approvals.
- Verify privileged credentials are isolated.
- Verify duplicate decisions and concurrent requests are handled safely.
- Verify database rollback and audit integrity using PostgreSQL.
- Review database grants, inherited privileges, and deployment configuration.

No production deployment is authorized by this document.
