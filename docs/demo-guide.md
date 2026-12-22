# Northstar Finance Intelligence — Demo Guide

## Overview

Northstar Finance Intelligence is a local, open-source enterprise finance AI application built for Northstar Global Manufacturing, a synthetic manufacturing company.

It helps finance analysts investigate blocked supplier invoices, understand financial discrepancies, and request authorized human review.

The system combines FastAPI, PostgreSQL, LangGraph, MCP, local Ollama/Qwen3 inference, Keycloak authentication, and a React/TypeScript frontend.

## Business scenario

A supplier invoice contains discrepancies between purchase orders, goods receipts, and invoiced amounts.

Finance analysts need to identify these discrepancies, explain why an invoice is blocked, and escalate unresolved exceptions without allowing AI agents to approve payments or modify financial transactions.

## Demonstration invoice

- Invoice: `INV-10482`
- Supplier: `SUP-0001`
- Purchase order: `PO-20841`
- Invoice amount: $54,500
- Stored ERP status: `DRAFT`
- Matching evaluation: `BLOCKED`

### Exception 1 — Price variance

Industrial Steel Sheets:

- Purchase order unit price: $300
- Invoice unit price: $345
- Price variance: 15%
- Allowed tolerance: 5%
- Result: `PRICE_EXCEPTION`

### Exception 2 — Receipt shortage

Precision Steel Rods:

- Ordered quantity: 200
- Received quantity: 150
- Invoiced quantity: 200
- Missing receipt quantity: 50
- Result: `RECEIPT_SHORTAGE`

## Demo walkthrough

### 1. Finance Analyst authentication

Sign in using the configured Finance Analyst test account through Keycloak.

### 2. AI invoice investigation

Open AI Investigations and investigate `INV-10482`.

The application retrieves invoice evidence, evaluates matching exceptions, and generates an explanation using the locally hosted `qwen3:4b-q4_K_M` model.

The matching evaluation remains `BLOCKED`, and human review is required.

### 3. Human exception review request

Select Request Exception Review.

During the verified local browser demonstration, approval request `#4` was created successfully.

### 4. Finance Analyst permissions

The Finance Analyst can view and submit review requests but does not see the manager's approval decision controls.

### 5. Finance Manager review

Sign out and sign in using the configured Approver test account.

Open Approvals and select Review Exception for a pending request.

The reviewer must provide a decision reason.

During the verified demonstration, request `#4` was rejected because the price and receipt discrepancies remained unresolved.

The decision records a review outcome; it does not authorize payment or release the invoice.

### 6. Audit history

The verified local demonstration produced:

- Audit event `142`: `INVESTIGATION COMPLETED`
- Audit event `144`: `APPROVAL DECISION RECORDED`
- Approval request `4`: `REJECTED`

Audit details included actor identifiers, request identifiers, and structured event metadata.

### 7. Verify invoice status

Open Invoices and locate `INV-10482`.

The invoice remained in its stored ERP status of `DRAFT` after the review rejection. Its previously evaluated matching status was `BLOCKED`.

## Reproducibility note

Approval request IDs, audit event IDs, actor IDs, and timestamps shown in this guide were captured during the November 28, 2026 local demonstration.

These values are environment-specific and may differ when the workflow is repeated against another database.

The demonstration requires locally configured PostgreSQL, Keycloak, Ollama, FastAPI, and React services, along with appropriate test accounts and synthetic finance data.

## Security and governance

- Keycloak-based authentication
- Role-specific Finance Analyst and Approver interfaces
- Restricted database identities
- Read-only financial investigation operations
- Human-controlled exception review decisions
- Audit event persistence and request-level traceability
- Separation between review outcomes and financial execution

## Verified local testing

- Backend regression: 315 passed, 10 skipped, 3 subtests passed
- Database security: 3 passed, 1 skipped
- Opt-in live multi-agent integration: 1 passed
- Frontend: 16 tests passed across 4 files
- Frontend lint and production build: passed
- Browser-based investigation, human review, rejection, and audit verification: passed

## Limitations

This is a local portfolio demonstration using synthetic financial data.

The demonstration does not establish production deployment, high availability, scalability, or performance under enterprise workloads.

Review decisions do not execute financial transactions. The browser verification confirms displayed workflow behavior; automated tests provide additional evidence for backend controls.

## Repository

https://github.com/poornima1508/northstar-agentic-ai-platform

## December 1, 2026 — Additional browser verification

A subsequent end-to-end browser demonstration verified the same synthetic invoice, `INV-10482`, using separate Finance Analyst and Finance Approver sessions.

1. The Finance Analyst ran a read-only investigation using the local Qwen3 model. Audit event `164` recorded `INVESTIGATION COMPLETED`.
2. The analyst created exception-review request `#7`. Audit event `165` recorded `APPROVAL REQUEST CREATED`.
3. The Finance Approver reviewed request `#7` and rejected it because the 15% price variance and 50-unit receipt shortage remained unresolved.
4. Audit event `166` recorded `APPROVAL DECISION RECORDED`, including the approver identity, decision reason, and request identifier.
5. The Finance Analyst performed another investigation. Audit event `167` recorded `INVESTIGATION COMPLETED`, with `read_only: true`, `evaluation_status: BLOCKED`, and `erp_invoice_status: DRAFT`.

The review rejection did not execute a payment or change the stored ERP invoice status.

### Latest backend regression

On December 1, 2026:

- Backend tests: **337 passed, 11 skipped, 7 subtests passed, 0 failed**.
- The skipped tests require explicit isolated database configuration or opt-in integration execution.
- Thirteen non-failing dependency deprecation warnings were reported.

These results supplement the earlier November 28 verification records above.

## December 2, 2026 — Final end-to-end verification

A subsequent local demonstration verified the Finance Analyst and Finance Manager workflow for synthetic invoice `INV-10482`.

- Investigation audit event `172` recorded `INVESTIGATION COMPLETED`.
- The Finance Analyst submitted exception-review request `#8`.
- The Finance Manager rejected request `#8` because the 15% unit-price variance exceeded the permitted 5% tolerance.
- Audit event `174` recorded `APPROVAL DECISION RECORDED`.
- A direct PostgreSQL query confirmed approval `#8` had status `REJECTED`, with the decision-maker identifier, reason, and timestamp populated.
- The rejection represented a human exception-review decision, not authorization to release payment.

Final local validation included 337 passing backend tests, 11 skipped tests, 7 passing subtests, and zero failures. The React/TypeScript frontend production build also completed successfully.

The skipped tests require dedicated test configuration or explicit opt-in execution. These results demonstrate local functional behavior and automated test coverage, not production deployment readiness.

## Application screenshots

The following screenshots were captured from the verified local application using synthetic financial data. The financial evidence screenshot is from December 22, 2026. The others were taken before the December 2026 changes, so their AI explanations are longer than current ones.

### AI investigation overview

![Northstar AI investigation overview](screenshots/01-investigation-overview.png)

### Financial evidence and AI explanation

![Northstar financial exceptions and AI explanation](screenshots/02-financial-evidence-ai-summary.png)

### Compliance and human-review safeguards

![Northstar compliance review and human oversight](screenshots/03-compliance-human-review.png)

### Human exception-review interface

![Northstar pending exception review with authorized decision controls](screenshots/04-human-exception-review.png)

This screenshot shows the approval-management interface for pending request `#3`. No decision was submitted for this request.

### Recorded human decision and audit history

![Northstar audit event showing rejected exception review](screenshots/05-approval-audit-history.png)

Audit event `144` records the rejection of request `#4`, including the decision reason and traceability metadata. This is a separate request from the pending review shown above.
