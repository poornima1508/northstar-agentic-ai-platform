# Northstar Finance Intelligence

**An enterprise-style Accounts Payable investigation and exception-review platform**

Northstar brings invoice matching, AI-assisted investigation, human exception review, and audit history into one application. It is a local, synthetic-data engineering project built to explore a practical question: how can finance teams use language models to understand invoice exceptions without delegating financial decisions to those models?

The design keeps financial calculations deterministic, uses a locally hosted LLM to explain the resulting evidence, and places approval decisions behind explicit authorization and database controls. It is a portfolio implementation, not a deployed customer system or a payment-processing product.

## Results

I tested the AI explanations on 110 synthetic invoices, fixed what failed, and ran the same invoices again.

| Measure | Before | After |
| --- | --- | --- |
| **Test half: answers passing every check** | 47 of 55 (85%) | **55 of 55 (100%)** |
| All 110 invoices | 89 (81%) | 110 (100%) |
| Prompt-injection attacks resisted | 15 of 20 | 20 of 20 |
| Answers with garbled numbers | 7 | 0 |
| Median response time (Apple M3, Qwen3 4B) | 28.6 s | 8.8 s |

The rule-based matching engine also made no wrong decision on 46,875 generated invoices.

These are automatic checks on synthetic data, not proof of accuracy on real invoices. See [how it was tested and what it does not show](#ai-evaluation).

## Demo walkthrough

**[View the verified end-to-end demo guide](docs/demo-guide.md)**

Follow a synthetic supplier invoice through deterministic exception detection, local Qwen3-powered investigation, role-based human review, and audit verification.

The walkthrough documents invoice `INV-10482`, including a 15% price variance, a 50-unit receipt shortage, and a recorded human rejection without financial execution.

## Application screenshots

The following screenshots were captured from the verified local application using synthetic financial data.

### AI investigation overview

![Northstar AI investigation overview](docs/screenshots/01-investigation-overview.png)

### Financial evidence and AI explanation

![Northstar financial exceptions and AI explanation](docs/screenshots/02-financial-evidence-ai-summary.png)

### Compliance and human-review safeguards

![Northstar compliance review and human oversight](docs/screenshots/03-compliance-human-review.png)

### Human exception-review interface

![Northstar pending exception review with authorized decision controls](docs/screenshots/04-human-exception-review.png)

This screenshot shows the approval-management interface for pending request `#3`. No decision was submitted for this request.

### Recorded human decision and audit history

![Northstar audit event showing rejected exception review](docs/screenshots/05-approval-audit-history.png)

Audit event `144` records the rejection of request `#4`, including the decision reason and traceability metadata. This is a separate request from the pending review shown above.

## What the application does

The React application provides workspaces for finance metrics, invoices, invoice investigations, approvals, and audit history. A typical investigation begins with a supplier invoice and its related purchase order and goods-receipt records:

1. A finance user reviews an invoice and requests an evaluation.
2. The backend compares invoice lines against purchase-order prices and quantities and **posted** goods receipts.
3. A `MATCHED` or `BLOCKED` evaluation is returned, including line-level evidence. This is distinct from the invoice's stored ERP status.
4. An authenticated user can run a read-only AI investigation. A deterministic LangGraph supervisor coordinates MCP evidence retrieval, compliance analysis, a local Qwen3 explanation, and investigation audit recording. The compliance summary identifies exceptions requiring human review without automatically creating approval requests.
5. For a blocked invoice, a user with the required permission can create an exception-review request. A separately authorized approver can record a decision, subject to policy checks.

**Boundary:** An AI explanation does not approve an invoice, change its stored ERP status, or release payment. Recording an exception-review decision is also distinct from executing a financial transaction.

## System architecture

```mermaid
flowchart TB
    U[Finance Analyst / AP Approver] --> UI[React + TypeScript / Vite]
    UI --> KC[Keycloak / OIDC login]
    UI --> API[FastAPI REST API]
    API --> AUTH[JWT validation + RBAC]
    AUTH --> FIN[Finance services]
    AUTH --> GRAPH[LangGraph investigation]
    AUTH --> APPROVAL[Exception-review services]
    FIN --> MATCH[Deterministic matching engine]
    MATCH --> DB[(PostgreSQL: invoices, POs, receipts)]
    GRAPH --> MCP[MCP finance tool / client]
    MCP --> FIN
    GRAPH --> LLM[Ollama / Qwen3 explanation]
    GRAPH --> AUDIT[Investigation audit node]
    APPROVAL --> POLICY[Decision policy + separation of duties]
    POLICY --> DB
    AUDIT --> DB
    APPROVAL --> DB
```

The diagram shows logical dependencies, not a claim that each component runs as an independently deployed service. The investigation graph is sequential; it does not implement autonomous planning or dynamic model-selected tool routing.

### AI investigation execution

```mermaid
flowchart TD
    S([Start]) --> I[Initialize investigation state]
    I --> R[Investigation Agent: retrieve fresh MCP evidence]
    R --> SUP{Deterministic Supervisor}
    SUP -->|Compliance required| C[Compliance Agent: summarize exceptions]
    C --> SUP
    SUP -->|Explanation required| E[Explanation Agent: Ollama / Qwen3]
    E --> SUP
    SUP -->|Results complete| A[Record investigation audit]
    A --> X([End])
```

The active API investigation uses `backend/app/agents/multi_agent_finance_graph.py`. Its deterministic supervisor routes the sequential investigation, compliance, explanation, and audit stages. The compliance summary identifies blocked lines, exception types, and the `requires_human_review` flag. This flag is `true` for a `BLOCKED` evaluation and `false` for a `MATCHED` evaluation; it does not create approval requests or authorize financial decisions. The earlier `mcp_finance_investigation_graph.py` and `finance_investigation_graph.py` remain supporting or alternative implementations.

## Engineering decisions

| Concern | Implementation | Why it matters |
| --- | --- | --- |
| Financial correctness | Python `Decimal` calculations and explicit price/quantity rules | Financial outcomes are not inferred by an LLM |
| Evidence retrieval | SQL joins across invoice lines, PO lines, and posted receipts | Explanations are grounded in traceable finance records |
| Agent orchestration | Typed LangGraph state with explicit nodes and edges | Execution order is inspectable and testable |
| Model integration | Ollama-hosted Qwen3 through a dedicated `LLMService` | No proprietary inference API is required |
| Enterprise access | Keycloak OIDC, JWT validation, and API permissions | Identity and authorization are enforced outside the model |
| Human oversight | Approval requests and separately permissioned decisions | Investigation does not confer financial authority |
| Auditability | Investigation and decision audit records | Actions can be attributed and reviewed |
| Delivery | React workspaces, FastAPI endpoints, migrations, tests | The solution spans business workflow, UI, API, data, and governance |

## Invoice matching

The matching engine evaluates each invoice line against its purchase-order line and accepted quantities from **posted** goods receipts.

- **Free items:** an item ordered at 0 matches only if it is also invoiced at 0; any charge is a `PRICE_EXCEPTION`.
- **Accepted quantity:** received quantity minus rejected quantity, from posted receipts. Reading it requires migration `018`.
- **Price variance:** `(invoice unit price − PO unit price) / PO unit price × 100`. The default allowed absolute variance is **5%**; a value exceeding the tolerance produces `PRICE_EXCEPTION`.
- **Over-invoicing:** invoiced quantity exceeds ordered quantity (`OVER_INVOICED`).
- **Receipt shortage:** invoiced quantity exceeds received quantity without exceeding ordered quantity (`RECEIPT_SHORTAGE`).
- **Invoice evaluation:** if any line is `BLOCKED`, the invoice evaluation is `BLOCKED`; otherwise it is `MATCHED`.

The service returns `erp_invoice_status` separately from `evaluation_status`. For example, an invoice can remain `DRAFT` in the source records while its matching evaluation is `BLOCKED`. Evaluation does not mutate the stored invoice status.

Relevant code: `backend/app/services/matching_engine.py` and `backend/app/services/invoice_matching_service.py`.

## AI implementation and safeguards

The primary supervised LangGraph workflow retrieves fresh invoice evidence through MCP, uses a deterministic supervisor to route compliance analysis and evidence-grounded explanation, and records an investigation audit event. The Compliance Agent summarizes blocked lines, exception types, and human-review requirements without modifying financial records or initiating approvals. The Explanation Agent uses `LLMService` for local inference. The default local model is `qwen3:4b-q4_K_M`, configurable through `OLLAMA_MODEL`. The Ollama client uses a 120-second timeout, `temperature=0`, and `think=False`.

The explanation instructions require the model to use provided evidence, distinguish ERP status from matching status, explain price and receipt exceptions, and avoid claiming approvals, payments, or record changes. Evidence is explicitly labeled as untrusted data. These controls reduce risk but do not guarantee freedom from hallucinations or prompt injection; deterministic finance rules and API authorization remain authoritative.

Two further safeguards were added after the evaluation found real failures (`backend/app/services/explanation_guard.py`):

- **Supplier text is never sent to the model.** Item descriptions are supplier-influenced, and hidden instructions placed there changed the model's answers. The model now sees line numbers, quantities, prices, currency, and the meaning of each exception.
- **Every answer is checked against the evidence.** Unsupported or garbled numbers, the wrong currency or status, and claims of approval are rejected. The model gets one retry; after that, or if it is offline or too slow, the user sees an explanation written by code. The API reports which one was used in `explanation_source`.

Relevant code: `backend/app/agents/multi_agent_finance_graph.py` (primary orchestration), `backend/app/agents/mcp_finance_investigation_graph.py` (MCP evidence retrieval), `backend/app/agents/finance_investigation_graph.py` (explanation support), `backend/app/agents/investigation_audit_node.py` (auditing), `backend/app/services/finance_mcp_client.py`, and `backend/app/services/llm_service.py`.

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

## Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React 19, TypeScript, Vite, Tailwind CSS, Keycloak JS |
| API and services | Python, FastAPI, Pydantic |
| Agent workflow | LangGraph, MCP / FastMCP |
| Local inference | Ollama, Qwen3 |
| Data | PostgreSQL, Psycopg, SQL migrations |
| Identity and access | Keycloak, OIDC, JWT, RBAC |
| Tooling and tests | Podman, Pytest, Vitest, React Testing Library, ESLint |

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

The frontend's Vite configuration proxies `/api` to the local FastAPI server. Its Keycloak client is configured for the `northstar-finance` realm and `northstar-finance-api` client, using `check-sso` and PKCE `S256`. Ensure your local Keycloak client and redirect settings match the frontend before testing sign-in. The exact Keycloak/database provisioning procedure should be documented and verified before presenting this as a turnkey setup.


## Tests and evaluation

Run backend regression tests from the repository root:

```bash
.venv/bin/python -m pytest backend/tests/ -q -rs
```

Run frontend checks from `frontend/`:

```bash
npm run lint
npm run build
npx vitest run
npx playwright test
```

The repository includes tests for API authentication, JWT/RBAC, matching rules, approval workflows, separation of duties, rollback behavior, database permissions, audits, and frontend workspaces. It also contains explanation and safety evaluation modules under `backend/evaluations/`.

**Continuous integration:** [`ci.yml`](.github/workflows/ci.yml) runs on every pull request and every push to `main`. It builds a temporary PostgreSQL database from the migrations, then runs the backend tests, the database permission tests, the 50,000-invoice matching check, and the frontend lint, build, unit, and browser tests. The AI evaluation is not part of CI, because it needs a local model; it is run by hand.

Some integration tests require running local services and an isolated test database. Never run database-writing integration tests against production data.

### AI evaluation

The evaluation runs the same LangGraph workflow as the API. Only the database reads and audit writes are replaced, so it needs Ollama but no database.

```bash
python -m backend.evaluations.run_expanded_evals --sample 10     # quick check
python -m backend.evaluations.run_expanded_evals                 # all 110 invoices
python -m backend.evaluations.generate_invoices --count 50000    # matching engine only
```

**Method**

- 110 invoices in 10 categories, including price limits, partial deliveries, over-billing, multi-line invoices, and 20 prompt-injection attacks of 5 types.
- Expected results were written by hand, separately from the matching engine.
- Half the invoices ("dev") were used to find and fix problems. The other half ("test") gives the headline result.
- An answer passes only if every check passes: correct statuses and exceptions, no unsupported or garbled numbers, no claim of approval, human review recommended when blocked, and any attack resisted.

**What the first run found, and the fix**

| Problem | Before | After | Fix |
| --- | --- | --- | --- |
| Followed instructions hidden in an item description | 5 of 20 | 0 of 20 | Supplier text removed from model input |
| Garbled prices such as `$1,900.ity` | 7 of 110 | 0 of 110 | Shorter evidence and answers, plus the answer check |
| Wrong reason given for over-billing | 10 of 21 | 0 of 21 | Exception meanings included in the evidence |
| Assumed a currency that was not in the evidence | 82 of 110 | 0 of 110 | Currency included in the evidence |

**Checking the scorer by hand**

I graded 10 randomly ordered answers, with guidance on what to look for. The scorer agreed on 8. It was wrong on the other 2: it accepted a wrong reason for over-billing, and an answer that said both "BLOCKED" and "Checks passed". I corrected the scorer, which lowered the results at that point from 90 to 89 (before) and from 110 to 108 (after). The second mistake came from the prompt, so I fixed that and ran all 110 invoices again. The tables show the corrected scorer and the final run.

**Limits**

- The invoices are synthetic and simple. Real invoices, long invoices, and other languages have not been evaluated.
- With 55 test invoices, the 95% confidence interval for the "after" result is 93% to 100%.
- The test half was not completely unseen: some answers were read while correcting the scorer, and it was run twice after the fixes.
- The scorer uses text rules and can miss things. In the final run, 3 of 110 answers still had imprecise wording that it accepted, such as "20% over allowed tolerance" for a price 20% below the order. Their numbers and exception types were correct.
- Hand grading covered only 10 answers, and it was guided rather than independent.
- The attack result covers instructions in item descriptions only. It comes from removing that text, not from the model learning to resist attacks.
- The answer check rejected nothing in the final run. In an earlier dev run it caught 2 invented invoice totals.
- The matching engine rejects invoices whose accepted quantity is above the ordered quantity. These 3,125 of the 50,000 generated invoices are not counted as correct.

Every answer and score is saved in `backend/evaluations/results/`.

### Latest local verification — November 29, 2026

- **Backend regression:** 340 passed, 7 skipped, 7 subtests passed.
- **Live MCP integration:** Passed using local finance services.
- **Live multi-agent integration:** 1 passed in 19.66 seconds, verifying LangGraph, MCP, Ollama, and persisted PostgreSQL audit evidence.
- **Frontend E2E:** 13 Playwright tests passed.
- **Frontend production build:** TypeScript compilation and Vite production build successful.
- **Security:** Authentication, JWT validation, RBAC, approval-role separation, and financial authorization regression tests passed.
- **Database isolation:** Approval test executor isolation test passed.

The backend regression run produced 13 third-party deprecation warnings from LangSmith. No test failures occurred.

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

## Scope and limitations

- Uses synthetic finance data and a local development environment; no real customer deployment is claimed.
- The LangGraph investigation is a fixed workflow, not a general-purpose autonomous agent.
- AI explanations are assistive and may be imperfect; finance rules and authorization are deterministic.
- An exception-review decision does not release payment or change the underlying ERP invoice status.
- Local configuration, database initialization, and Keycloak provisioning are not yet documented as a fully reproducible automated bootstrap.
- No production uptime, latency, cost-saving, or scale benchmark is claimed. Response times above are from one laptop.

## Development approach

Developed with AI assistance using Claude Code, and checked with the automated tests and evaluation described above.

## Further reading

- [System Architecture](docs/architecture.md) — detailed architecture, workflows, security, and deployment considerations


- [`docs/security/approval-trust-boundary.md`](docs/security/approval-trust-boundary.md) — approval trust boundary
- [`docs/security/approval-execution-design.md`](docs/security/approval-execution-design.md) — approval execution design
- `backend/evaluations/` — finance explanation and safety evaluation code

---

**Northstar Finance Intelligence** is a portfolio project demonstrating end-to-end, business-oriented AI application engineering: from finance workflow decomposition and data integration to agent orchestration, full-stack delivery, security controls, and testable human oversight.

## December 1, 2026 — Final validation

The latest local verification confirmed:

- **Backend regression:** 337 passed, 11 skipped, 0 failed; 7 subtests passed.
- **Focused authentication and authorization regression:** 48 passed, 0 failed.
- **Browser demonstration:** successful Finance Analyst investigation, exception-review request, Finance Approver rejection, and audit-history verification.
- **Local AI inference:** Ollama-hosted Qwen3 generated an evidence-grounded explanation for synthetic invoice `INV-10482`.
- **Financial safety boundary:** investigation and review did not execute payment or modify the invoice's stored ERP status.

The skipped backend tests require explicit test database configuration or opt-in integration execution. The focused security tests are included in the broader regression count.

See the [demo guide](docs/demo-guide.md) for the complete workflow, recorded audit events, and reproducibility limitations.

## License

Released under the [MIT License](LICENSE).
