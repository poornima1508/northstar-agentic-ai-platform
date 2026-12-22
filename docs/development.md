# Development guide

Setup, tests, matching rules, and API routes. For an overview, see the [README](../README.md).

## Local development

**Prerequisites:** Python (the project has been developed with Python 3.14), Node.js/npm compatible with the checked-in Vite version, PostgreSQL, Keycloak, Ollama, and Podman or equivalent local container tooling. `scripts/setup_test_database.py` builds the test database, roles, and synthetic data on a new, empty PostgreSQL server. The Keycloak realm and client must still be prepared separately.

```bash
# Clone your authorized copy of the repository, then from its root:
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set database, Keycloak, and Ollama variables using `.env.example` as the starting point. Never commit `.env` or credentials. Local development has used PostgreSQL on port `5433`, Keycloak on `8081` as the frontend HTTP fallback (the verified local HTTPS setup uses `https://localhost:8443` through `VITE_KEYCLOAK_URL`), Ollama on `11434`, and FastAPI on `8000`; these are development conventions, not production deployment settings.

```bash
ollama pull qwen3:4b-q4_K_M
PYTHONPATH="$PWD" uvicorn backend.app.main:app --reload
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

The frontend's Vite configuration proxies `/api` to the local FastAPI server. Its Keycloak client is configured for the `northstar-finance` realm and `northstar-finance-api` client, using `check-sso` and PKCE `S256`. Ensure your local Keycloak client and redirect settings match the frontend before testing sign-in.

## Tests

From the repository root:

```bash
.venv/bin/python -m pytest backend/tests/ -q -rs
```

From `frontend/`:

```bash
npm run lint
npm run build
npx vitest run
npx playwright test
```

Tests that need special logins or running services are skipped unless they are switched on. Never run database-writing tests against production data.

### Backend container

This builds the backend image and checks it with a temporary database. It needs Docker, or Podman with `CONTAINER_TOOL=podman` before the script.

```bash
docker build --file Containerfile.backend --tag northstar-backend:local .
scripts/smoke_test_container.sh northstar-backend:local
```

The check confirms that the container runs as a restricted user, starts, reaches its database, refuses requests without a sign-in, and reports a lost database.

### Live multi-agent test

Live multi-agent integration tests are opt-in and require the isolated test database and running local services. Their results are separate from the standard regression results.


To explicitly run the live multi-agent integration test, configure the isolated API test database, start the required local services, and set `NORTHSTAR_RUN_LIVE_GRAPH_TESTS=1` before running:

```bash
.venv/bin/python -m pytest backend/tests/test_multi_agent_live_end_to_end.py -v
```

The live integration test requires an isolated PostgreSQL instance and these environment variables:

| Variable | Required value or purpose |
| --- | --- |
| `NORTHSTAR_RUN_LIVE_GRAPH_TESTS` | `1` |
| `NORTHSTAR_ENV` | `test` |
| `DB_HOST` | `127.0.0.1` |
| `DB_PORT` | `5434` |
| `DB_NAME` | `northstar_finance_test` |
| `DB_USER` | `northstar_api_login` |
| `DB_PASSWORD` | Isolated API account password |
| `FINANCE_READER_DB_NAME` | `northstar_finance_test` |
| `FINANCE_READER_DB_USER` | `northstar_finance_reader_login` |
| `FINANCE_READER_DB_PASSWORD` | Isolated Finance Reader password |
| `ROLLBACK_DB_USER` | Isolated audit-verification account |
| `ROLLBACK_DB_PASSWORD` | Audit-verification account password |

The test exercises real MCP, LangGraph, Ollama, and PostgreSQL audit persistence. Its rollback-only verification connection independently reads the committed audit event.

Keep all passwords in ignored local files or environment variables. Never commit credentials. Do not run this database-writing integration test against development or production databases.

## Invoice matching

The matching engine evaluates each invoice line against its purchase-order line and accepted quantities from **posted** goods receipts.

- **Free items:** an item ordered at 0 matches only if it is also invoiced at 0; any charge is a `PRICE_EXCEPTION`.
- **Accepted quantity:** received quantity minus rejected quantity, from posted receipts. Reading it requires migration `018`.
- **Price variance:** `(invoice unit price − PO unit price) / PO unit price × 100`. The default allowed absolute variance is **5%**; a value exceeding the tolerance produces `PRICE_EXCEPTION`.
- **Over-invoicing:** invoiced quantity exceeds ordered quantity (`OVER_INVOICED`).
- **Receipt shortage:** invoiced quantity exceeds received quantity without exceeding ordered quantity (`RECEIPT_SHORTAGE`).
- **Total over-billing:** this invoice and other invoices for the same order line together bill more than the accepted quantity (`TOTAL_OVERBILLED`). Cancelled invoices are not counted. Every invoice involved is blocked, because the code cannot tell which one is correct; a person has to cancel the wrong one in the source records, which this application does not do. The same goods billed under a different purchase order are not detected.
- **Invoice evaluation:** if any line is `BLOCKED`, the invoice evaluation is `BLOCKED`; otherwise it is `MATCHED`.

The service returns `erp_invoice_status` separately from `evaluation_status`. For example, an invoice can remain `DRAFT` in the source records while its matching evaluation is `BLOCKED`. Evaluation does not mutate the stored invoice status.

Relevant code: `backend/app/services/matching_engine.py` and `backend/app/services/invoice_matching_service.py`.

## Human exception review and governance

Approval requests can be created only for invoices whose matching evaluation is `BLOCKED`. The requester is derived from verified JWT claims rather than a user-supplied identity field.

An authorized exception-review decision records `APPROVED` or `REJECTED`, together with an approver identity and reason. The isolated approval executor implements additional controls:

- Requesters cannot approve their own requests.
- An AP Manager cannot approve a USD invoice **above $10,000**; exactly $10,000 is within the limit.
- The executor rejects non-USD invoices for AP Manager approval.
- A `SELECT ... FOR UPDATE` lock and pending-state condition protect the decision update against conflicting changes.
- The decision update and its audit insertion occur in one database transaction.

The executor's contract requires the calling layer to authenticate and authorize the approver; its internal checks are additional business controls. The legacy financial authorization endpoint is disabled. **Exception-review approval is not payment execution.**

Relevant code: `backend/app/services/approval_executor_service.py`, `backend/app/services/approval_limit_policy.py`, `backend/app/security/`, and `docs/security/`.

## API surface

The following routes are defined in `backend/app/main.py`. Protected operations require the relevant authenticated identity and permission; request and response schemas are defined in the application code.

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Process health |
| `GET` | `/ready` | Readiness |
| `GET` | `/api/v1/dashboard/metrics` | Finance dashboard metrics |
| `GET` | `/api/v1/invoices` | Invoice list |
| `GET` | `/api/v1/invoices/{invoice_id}/evaluation` | Deterministic invoice evaluation |
| `POST` | `/api/v1/invoices/{invoice_id}/investigations` | Audited AI investigation |
| `GET` | `/api/v1/approvals` | Approval requests |
| `POST` | `/api/v1/approvals` | Create a request for a blocked invoice |
| `POST` | `/api/v1/approvals/{approval_id}/exception-review/decision` | Record authorized human decision |
| `GET` | `/api/v1/audit-events` | Audit history |

When running locally, FastAPI's generated API documentation is available at `http://127.0.0.1:8000/docs` if enabled in the app configuration.

## Repository map

```text
backend/
  app/
    agents/           LangGraph investigation workflows and audit node
    mcp/              MCP finance server
    security/         JWT, RBAC, financial authorization boundaries
    services/         Matching, approvals, dashboard, audit, LLM integration
    tools/            Finance tool functions
    main.py           FastAPI routes
  evaluations/        Explanation and safety evaluation cases/runners
  tests/              Backend and security regression tests
db/
  migrations/         Schema, approval, audit, and permission migrations
  seeds/              Synthetic sample and test invoices
docs/
  security/           Existing approval trust-boundary and execution design
frontend/
  src/pages/          Dashboard, invoices, investigations, approvals, audit
  src/auth/           Keycloak initialization
  src/services/       API clients
  src/test/           Frontend tests
scripts/              Keycloak and backend security test helpers
tests/                Additional approval executor integration test
```
