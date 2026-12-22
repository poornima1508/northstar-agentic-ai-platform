# Northstar Finance Intelligence — System Architecture

**Status:** Portfolio implementation using synthetic finance data. **Scope:** Current logical architecture and operational behavior verified from the reviewed source files. This is not a claim of production deployment or measured scale.

## 1. Architectural context and boundaries

Northstar supports two distinct workflows: **read-only invoice investigation** and **human exception-review decisions**. Both operate on a shared finance domain but have different permissions and side effects. The React UI is a client; FastAPI is the application boundary; PostgreSQL stores finance and governance records. Keycloak is the identity provider. A local Ollama-hosted Qwen3 model explains structured evidence, but it does not authorize or execute financial changes.

```mermaid
flowchart LR
  USER[Finance analyst / AP approver]
  subgraph Client[Browser]
    UI[React / TypeScript workspaces]
    KJS[Keycloak JS client]
  end
  subgraph Identity[Identity boundary]
    KC[Keycloak OIDC realm]
  end
  subgraph Application[FastAPI application boundary]
    AUTH[JWT verification and RBAC]
    ROUTES[REST endpoints]
    FIN[Invoice / matching services]
    GRAPH[Supervised LangGraph multi-agent investigation]
    INVEST[Investigation Agent]
    SUP[Deterministic Supervisor]
    COMP[Compliance Agent]
    EXPL[Explanation Agent]
    AUDITNODE[Investigation Audit Node]
    INVEST --> SUP
    SUP -->|Compliance needed| COMP
    COMP --> SUP
    SUP -->|Explanation needed| EXPL
    EXPL --> SUP
    SUP -->|Results complete| AUDITNODE
    APPROVAL[Exception-review services]
    AUDIT[Audit services]
  end
  subgraph AI[Local AI integration]
    MCPCLIENT[MCP client]
    MCPSERVER[FastMCP finance server]
    OLLAMA[Ollama / Qwen3]
  end
  subgraph Data[PostgreSQL boundary]
    DB[(Invoices, POs, receipts,
approval requests, audit events)]
  end
  USER --> UI
  UI --> KJS
  KJS <-->|OIDC / PKCE| KC
  UI -->|Bearer token + API request| ROUTES
  ROUTES --> AUTH
  AUTH --> FIN
  AUTH --> GRAPH
    GRAPH --> INVEST
  AUTH --> APPROVAL
  FIN --> DB
  INVEST --> MCPCLIENT
  MCPCLIENT <-->|MCP over stdio| MCPSERVER
  MCPSERVER --> FIN
  EXPL --> OLLAMA
  AUDITNODE --> AUDIT
  APPROVAL --> DB
  AUDIT --> DB
```

**Diagram interpretation:** These are logical modules and trust boundaries. The diagram does not imply independent containerized microservices or a deployed service mesh. In local development, Vite proxies `/api` to FastAPI. The frontend uses Keycloak `check-sso` and PKCE S256; API permissions are enforced server-side, not by the browser alone.

## 2. Component responsibilities

| Component | Responsibility | Key source files |
| --- | --- | --- |
| React workspaces | Finance dashboard, invoice list, investigations, approvals, audit history | `frontend/src/pages/` |
| Authentication | OIDC session initialization; server-side JWT and permission checks | `frontend/src/auth/`, `backend/app/security/` |
| FastAPI | Route validation, dependency-based access checks, response/error boundaries | `backend/app/main.py` |
| Invoice matching | Query finance evidence; evaluate prices, quantities and posted receipts | `backend/app/services/invoice_matching_service.py`, `matching_engine.py` |
| Agent orchestration | Deterministic supervisor routes investigation, compliance, explanation, and audit stages | `backend/app/agents/multi_agent_finance_graph.py` |
| MCP integration | Invoke finance evaluation through an MCP client/server interface | `backend/app/services/finance_mcp_client.py`, `backend/app/mcp/finance_mcp_server.py` |
| LLM service | Call local Ollama model with evidence and restrictive explanation instructions | `backend/app/services/llm_service.py` |
| Exception review | Create pending requests, record authorized human decisions | `backend/app/services/approval_service.py`, `approval_executor_service.py` |
| Persistence and audit | Finance entities, approval state, audit events and database permissions | `db/migrations/`, `backend/app/services/audit_service.py` |

## 3. Read-only AI investigation: sequence and data flow

```mermaid
sequenceDiagram
  autonumber
  actor Analyst
  participant UI as React UI
  participant API as FastAPI
  participant Auth as JWT / RBAC
  participant Graph as LangGraph
  participant Supervisor as Deterministic Supervisor
  participant Compliance as Compliance Agent
  participant MCP as MCP finance tool
  participant Finance as Invoice matching
  participant DB as PostgreSQL
  participant LLM as Ollama / Qwen3
  participant Audit as Audit node
  Analyst->>UI: Investigate invoice
  UI->>API: POST /api/v1/invoices/{id}/investigations
  API->>Auth: Verify token and permission
  alt Unauthorized
    Auth-->>API: Deny request
    API-->>UI: 401 / 403
  else Authorized
    API->>Graph: Invoice ID + actor/request context
    Graph->>MCP: Fetch invoice evaluation
    MCP->>Finance: Evaluate invoice
    Finance->>DB: Read header, PO lines, posted receipts
    DB-->>Finance: Evidence
    Finance-->>MCP: Structured evaluation
    MCP-->>Graph: Evaluation
    Graph->>Supervisor: Evidence retrieved
    Supervisor->>Compliance: Evaluate invoice exceptions
    Compliance-->>Supervisor: Compliance summary
    Supervisor-->>Graph: Route to explanation
    Graph->>LLM: Explain supplied evidence
    LLM-->>Graph: Explanation + model metadata
    Graph->>Supervisor: Explanation completed
    Supervisor-->>Graph: Route to audit
    Graph->>Audit: Record investigation event
    Audit->>DB: Insert audit event
    Graph-->>API: Evaluation + compliance summary + explanation + audit ID
    API-->>UI: Investigation response
  end
```

The active investigation endpoint uses `multi_agent_finance_graph.py`. Its initialization node clears intermediate state before the Investigation Agent retrieves fresh evidence through MCP. A deterministic Supervisor then routes execution to the Compliance Agent, Explanation Agent, and Audit Node according to the available graph state. The Compliance Agent summarizes blocked lines, exception types, and human-review requirements; it does not approve invoices or create approval requests. The Explanation Agent uses local Ollama inference, while the Audit Node records the investigation event.

The workflow is sequential and state-driven, not autonomous LLM planning or parallel agent execution. The older `mcp_finance_investigation_graph.py` and `finance_investigation_graph.py` implementations remain supporting or alternative graph implementations, not the primary API orchestration path. The `read_only` result flag refers to financial records; investigation auditing still writes an event.

### Financial evidence contract

The invoice service reads the persisted `erp_invoice_status` separately from the computed `evaluation_status`. It joins supplier invoice lines to purchase order lines and sums only goods receipt quantities where the receipt is `POSTED`. Each line is checked with Python `Decimal` arithmetic:

- Price exception if `abs((invoice_price - po_price) / po_price * 100) > 5` (default percentage tolerance).
- `OVER_INVOICED` if invoiced quantity exceeds ordered quantity.
- `RECEIPT_SHORTAGE` if invoiced quantity exceeds posted received quantity without exceeding ordered quantity.
- `TOTAL_OVERBILLED` if all invoices for the order line that are not cancelled together bill more than the accepted quantity.
- Invoice-level `BLOCKED` if any line is blocked; otherwise `MATCHED`.

A `MATCHED` evaluation is **not** a payment or approval. A `BLOCKED` evaluation does **not** overwrite the stored ERP invoice status.

### LLM trust boundary

The LLM receives serialized finance evaluation evidence and instructions to explain only that evidence, distinguish stored versus computed status, and avoid claims of approval/payment. The default Ollama model is `qwen3:4b-q4_K_M`; generation uses `temperature=0`, `think=False`, and a 120-second client timeout. These are consistency and safety measures, **not guarantees** of correctness or prompt-injection resistance. The model's output is explanatory text, never an authorization token or financial command.

## 4. Exception review: state, authorization, and transaction boundaries

```mermaid
sequenceDiagram
  autonumber
  actor Analyst
  actor Approver
  participant API as FastAPI
  participant Match as Matching service
  participant DB as PostgreSQL
  participant Policy as Approval executor / policy
  Analyst->>API: POST /api/v1/approvals
  API->>API: Verify RUN_INVESTIGATION permission
  API->>Match: Evaluate invoice
  Match->>DB: Read invoice / PO / receipts
  alt Not BLOCKED
    API-->>Analyst: 409 Conflict
  else BLOCKED
    API->>DB: Create pending request + audit
    API-->>Analyst: 201 Created
  end
  Approver->>API: POST /api/v1/approvals/{id}/exception-review/decision
  API->>API: Verify APPROVE_ACTION permission
  API->>Policy: Record decision with verified identity
  Policy->>DB: SELECT request FOR UPDATE
  Policy->>Policy: Validate pending state and separation of duties
  alt APPROVED
    Policy->>DB: Read invoice amount and currency
    Policy->>Policy: Require USD and amount <= $10,000
  end
  Policy->>DB: Update decision + insert audit in transaction
  DB-->>API: Committed result
  API-->>Approver: Recorded exception-review decision
```

**Approval control details verified in source:**

- The request creator is identified from the authenticated JWT; a non-`BLOCKED` invoice cannot initiate this request through the reviewed endpoint.
- The exception-review decision endpoint requires `APPROVE_ACTION` permission. The executor explicitly expects the caller to have verified JWT and permissions; the executor adds business controls.
- The executor checks that the approver differs from the requester, validates a pending request, locks the request row with `SELECT ... FOR UPDATE`, and updates only when status is `PENDING_APPROVAL`.
- For an **approval** decision, the executor requires a USD invoice and applies the AP Manager limit of **$10,000 inclusive**. The shown limit function does not apply that amount restriction to rejection decisions.
- Decision update and audit-event insertion run within the same database connection context, supporting atomicity under normal transaction semantics.
- Recording an exception-review decision is not the same as posting a payment or changing the supplier invoice's stored status. A legacy financial-authorization endpoint is disabled in the reviewed API.

## 5. Security and data boundaries

| Boundary | Controls evidenced in the reviewed code | Important caveat |
| --- | --- | --- |
| Browser → identity provider | Keycloak JS, OIDC, PKCE S256, `check-sso` | `check-sso` does not itself require every visitor to log in |
| Browser → API | Bearer JWT; server-side authentication and permission dependencies | UI hiding alone is not authorization |
| API → finance records | Parameterized SQL queries, restricted database roles and permissions | Review deployed DB grants separately |
| AI → finance | MCP exposes evaluation; LLM receives structured evidence | Prompt constraints alone do not prevent all unsafe outputs |
| Human → approval | Permission check, role validation, separation of duties, amount/currency policy | Caller must verify identity before invoking executor |
| Application → audit | Investigation and decision audit records with actor attribution | Audit retention and tamper-evidence guarantees not established here |

The repository includes database migrations for approval controls and restricted permissions, plus security design notes under `docs/security/`. Avoid claiming encryption at rest, distributed tracing, SOC 2 compliance, production high availability, or penetration-test certification without separate evidence.

## 6. API surface

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Health |
| GET | `/ready` | Readiness |
| GET | `/api/v1/dashboard/metrics` | Finance dashboard metrics |
| GET | `/api/v1/invoices` | Invoice list |
| GET | `/api/v1/invoices/{invoice_id}/evaluation` | Deterministic matching result |
| POST | `/api/v1/invoices/{invoice_id}/investigations` | AI-assisted investigation |
| GET | `/api/v1/approvals` | Approval request list |
| POST | `/api/v1/approvals` | Create exception-review request |
| POST | `/api/v1/approvals/{approval_id}/exception-review/decision` | Record authorized decision |
| GET | `/api/v1/audit-events` | Audit history |

This inventory is derived from the inspected `backend/app/main.py` route declarations. Exact request/response schemas should be copied from FastAPI OpenAPI output or Pydantic models before publishing full example payloads.

## 7. Runtime topology: implemented vs. production considerations

**Current local development:** Vite frontend with `/api` proxy to FastAPI; Keycloak on local port 8081; FastAPI on 8000; PostgreSQL on 5433; Ollama on 11434. The project uses local tooling and synthetic records. This is a development topology, not a measured production deployment.

**Potential production design (not implemented/verified):** reverse proxy and TLS termination, managed secrets, independent service health checks, database backup/restore procedures, deployment automation, model concurrency limits, queueing for long-running investigations, rate limiting, observability dashboards, and explicit audit retention. These are recommendations, not existing Northstar features.

### Failure modes and engineering considerations

| Failure / risk | Current observable boundary | Additional production work |
| --- | --- | --- |
| Invalid JWT or missing permission | API access denied by authentication/authorization checks | Centralized identity monitoring and policy testing |
| Missing invoice or invoice lines | Evaluation raises `ValueError`; API maps relevant cases to safe errors | Standardized error envelope and correlation tracing |
| Ollama unavailable or empty output | `LLMServiceError` for specified client/connection failures and empty response | Retry policy, circuit breaker, time budget, model health checks |
| Concurrent approval decisions | Row lock and conditional pending-state update | Load and contention tests |
| Audit write failure | Audit is part of graph completion / approval transaction path | Document explicit rollback and incident handling for every route |
| Prompt injection in source evidence | Evidence labeled untrusted; restrictive system instructions | Adversarial evals and output verification |

## 8. Engineering ownership: AI Engineer and Forward Deployed Engineer

Northstar demonstrates **AI Engineering** through deterministic-evidence grounding, typed LangGraph orchestration, MCP integration, a reusable Ollama model service, evaluation modules, and a clear distinction between probabilistic explanation and authoritative finance rules.

It demonstrates **Forward Deployed Engineering-style delivery** through decomposition of an Accounts Payable problem, finance domain modeling, PostgreSQL integration, role-specific React workflows, FastAPI APIs, human approval controls, auditability, and tests covering both expected and failure paths. This is a portfolio simulation of enterprise delivery, not evidence of a live customer engagement.

## 9. Source map and verification checklist

- **API routes:** `backend/app/main.py`
- **Invoice matching:** `backend/app/services/matching_engine.py`, `invoice_matching_service.py`
- **Primary multi-agent orchestration:** `backend/app/agents/multi_agent_finance_graph.py`
- **Supporting investigation and explanation:** `backend/app/agents/mcp_finance_investigation_graph.py`, `backend/app/agents/finance_investigation_graph.py`
- **Investigation auditing:** `backend/app/agents/investigation_audit_node.py`
- **MCP transport:** `backend/app/services/finance_mcp_client.py`, `backend/app/mcp/finance_mcp_server.py`
- **Model configuration:** `backend/app/services/llm_service.py`
- **Approval policy/executor:** `backend/app/services/approval_limit_policy.py`, `approval_executor_service.py`
- **Identity:** `frontend/src/auth/`, `backend/app/security/`
- **UI:** `frontend/src/pages/`
- **Database:** `db/migrations/`
- **Tests and evaluation:** `backend/tests/`, `frontend/src/test/`, `backend/evaluations/`

**Before publishing:** confirm exact runtime URLs in source (pasted terminal transcripts sometimes format them as Markdown links); confirm full endpoint response models and error behavior; rerun backend/frontend tests; capture sanitized UI screenshots; confirm any claimed test totals against the current commit. Do not publish real credentials or sensitive finance records.

## 10. System Requirements and Design Constraints

### 10.1 Business context

Northstar is a portfolio simulation of an enterprise Accounts Payable workflow. Its primary objective is to help finance analysts investigate blocked invoices using verifiable ERP evidence, while allowing authorized AP managers to review exceptions under explicit financial controls.

The architecture separates deterministic financial decisions from probabilistic AI-generated explanations. The language model does not determine invoice matching outcomes, approve exceptions, or execute payments.

### 10.2 Functional requirements

| ID | Requirement | Implementation |
| --- | --- | --- |
| FR-01 | Display invoice and finance dashboard information | React workspaces and FastAPI endpoints |
| FR-02 | Evaluate invoice exceptions against purchase orders and posted receipts | PostgreSQL-backed matching service |
| FR-03 | Identify price, quantity, and receipt discrepancies | Deterministic matching engine |
| FR-04 | Generate an evidence-grounded investigation explanation | LangGraph, MCP, and local Ollama model |
| FR-05 | Record investigation activity | Audit-writing stage in the investigation workflow |
| FR-06 | Create exception-review requests | Approval API and PostgreSQL persistence |
| FR-07 | Enforce authorized review decisions | JWT permissions, role checks, approval policy, and transactional executor |
| FR-08 | Display approval and audit history | Role-specific frontend workspaces and API endpoints |

### 10.3 Non-functional requirements

The following distinguishes existing architectural controls from proposed production requirements. Numerical service-level objectives have not been measured or established for this local portfolio deployment.

| Quality attribute | Current design | Production requirement or validation work |
| --- | --- | --- |
| Security | Keycloak authentication, JWT validation, permission checks, restricted database roles | TLS, managed secrets, access reviews, penetration testing |
| Correctness | Decimal-based matching and explicit financial approval rules | Financial reconciliation tests and broader edge-case coverage |
| Consistency | Transactional approval updates and row-level locking | Concurrent-load validation and recovery testing |
| Auditability | Investigation and approval audit records | Defined retention, integrity monitoring, and export procedures |
| Availability | Local service dependencies with explicit error handling | Availability objectives, health monitoring, and recovery procedures |
| Performance | Synchronous investigation path using a local LLM | Establish latency budgets and benchmark model throughput |
| Scalability | Locally hosted application and model runtime | Load testing, capacity planning, and controlled horizontal scaling |
| Maintainability | Separated frontend, API, service, agent, and database layers | CI quality gates, versioned contracts, and deployment automation |

### 10.4 Architectural constraints and trade-offs

- **Local-first development:** The project uses local infrastructure and an open-weight model to avoid dependence on paid inference services. This reduces external service dependencies but places model performance and capacity limits on the local host.
- **Deterministic finance rules:** Matching and approval policies remain in application code rather than LLM prompts. This favors reproducibility, testability, and financial control over autonomous decision-making.
- **Read-only AI investigation:** The agent retrieves evidence and explains exceptions without modifying financial records. This limits automation scope but reduces the risk of unauthorized actions.
- **Human-controlled exception review:** Approval decisions require verified authorization and transactional policy enforcement. The decision workflow does not execute payments.
- **Synchronous model invocation:** The current investigation path is straightforward to trace and debug. Long-running requests, concurrent inference, and request timeouts require additional production design.


## 11. Database Design and Transaction Consistency

### 11.1 Data model

Northstar uses PostgreSQL to store synthetic supplier, purchase order, goods receipt, invoice, approval, and audit records.

The database schema is maintained through 14 SQL migrations in `db/migrations/`.

Core relationships:
- One supplier can have multiple purchase orders and invoices.
- One purchase order can contain multiple purchase order lines.
- Goods receipts and receipt lines reference purchase orders and their lines.
- Supplier invoices contain invoice lines linked to purchase order lines.
- Each invoice can have multiple approval requests and audit events.

Composite foreign keys enforce consistency between related financial records.

### 11.2 Database integrity constraints

Northstar enforces financial data integrity at the database level, independently of frontend and API validation.

Implemented controls include:

- **Primary keys:** Uniquely identify suppliers, purchase orders, receipts, invoices, approvals, and audit events.
- **Foreign keys:** Prevent references to nonexistent parent records.
- **Composite foreign keys:** Ensure related invoices, purchase orders, and receipt lines reference consistent purchase-order relationships.
- **Unique constraints:** Prevent duplicate supplier invoice numbers and duplicate line positions within their parent records.
- **Check constraints:** Validate quantities, prices, dates, currencies, and allowed status values.
- **Audit validation:** Require valid actor information and JSON objects for audit event data.

These controls protect financial correctness even when invalid data reaches the database through an application defect.


### 11.3 Approval transactions and concurrency

Northstar uses PostgreSQL transactions to keep approval decisions and their audit records consistent.

The approval executor follows this sequence:

1. Validate the approval request ID, approver identity, decision, and reason.
2. Retrieve the approval request using `SELECT ... FOR UPDATE`.
3. Verify the request is eligible for a decision.
4. Prevent the requester from approving their own request.
5. For approved decisions, enforce USD currency and the AP Manager's $10,000 approval limit.
6. Update the request only when its status is `PENDING_APPROVAL`.
7. Insert the approval audit event within the same transaction.

**Concurrency control:** Row-level locking serializes competing decisions for the same approval request. The conditional status update prevents a previously finalized request from being approved or rejected again.

**Atomicity:** The database connection context commits the approval update and audit insertion together when successful, or rolls them back if an exception occurs.

**Authorization boundary:** The calling API must verify the approver's JWT and permissions before invoking the executor.

Recording an approval decision does not execute payment or change the ERP invoice status.

**Least-privilege database access:** The approval executor uses a dedicated database role. Migration 014 grants column-level SELECT access to `invoice_id`, `total_amount`, and `currency_code` in `public.supplier_invoices`. This supports approval validation without granting unrestricted invoice-table access. The migration requires verification during fresh database provisioning.


### 11.4 Indexing and query performance

Northstar uses PostgreSQL indexes to support efficient access to financial records.

Verified indexes include:

- `invoice_audit_events_invoice_time_idx`: Supports invoice-related audit-history queries.
- `invoice_approval_requests_invoice_idx`: Supports retrieving approval requests associated with an invoice.
- Primary-key and unique-constraint indexes: Support record identification and uniqueness enforcement.

**Indexing trade-off:** Indexes can improve read performance but consume storage and add overhead to inserts and updates.

**Production improvements (not implemented or benchmarked):**

- Use `EXPLAIN ANALYZE` to identify expensive queries.
- Review indexes for invoice filtering, approval status, and audit pagination.
- Evaluate keyset pagination for large audit histories.
- Monitor slow queries, database connections, and lock contention.
- Benchmark indexing changes before introducing additional indexes.

Index selection should be based on measured query patterns rather than assumptions.


### 11.5 Entity-relationship diagram

The following diagram summarizes the main PostgreSQL relationships. Composite foreign-key constraints provide additional consistency guarantees beyond those illustrated.

```mermaid
erDiagram
    suppliers ||--o{ purchase_orders : supplies
    suppliers ||--o{ supplier_invoices : issues
    purchase_orders ||--o{ purchase_order_lines : contains
    purchase_orders ||--o{ goods_receipts : receives
    goods_receipts ||--o{ goods_receipt_lines : contains
    purchase_order_lines ||--o{ goods_receipt_lines : references
    purchase_orders ||--o{ supplier_invoices : billed_against
    supplier_invoices ||--o{ supplier_invoice_lines : contains
    purchase_order_lines ||--o{ supplier_invoice_lines : matched_against
    supplier_invoices ||--o{ invoice_approval_requests : requires_review
    supplier_invoices ||--o{ invoice_audit_events : records
```

## 12. API Design and Service Communication

### 12.1 API architecture

Northstar exposes REST endpoints through FastAPI.

The React frontend sends requests through the Vite development proxy to the FastAPI backend. The backend handles authentication, authorization, financial evaluation, approval workflows, and AI investigations.

The API acts as the controlled entry point between the user interface and the finance services.

### 12.2 Service boundaries

- **Frontend:** Presents finance dashboards, invoices, investigations, approvals, and audit history.
- **FastAPI:** Exposes HTTP endpoints and enforces request-level security.
- **Finance services:** Apply deterministic matching and approval policies.
- **LangGraph:** Coordinates the read-only investigation workflow.
- **MCP:** Provides a structured interface for retrieving financial evidence.
- **Ollama:** Generates explanations from supplied evidence.
- **PostgreSQL:** Stores financial records, approval decisions, and audit events.

The LLM is not an authorization authority and cannot independently execute financial actions.


### 12.3 Invoice investigation request lifecycle

The supervised multi-agent investigation follows these logical steps:

1. A Finance Analyst selects an invoice in the React application.
2. The frontend submits an investigation request to FastAPI.
3. The API validates the caller's identity and required permissions.
4. LangGraph initializes the workflow, clearing caller-supplied intermediate results.
5. The Investigation Agent retrieves fresh deterministic invoice evidence through MCP.
6. The Supervisor Agent checks shared state and routes to the Compliance Agent.
7. The Compliance Agent summarizes blocked lines, exception types, and whether human review is required.
8. The Supervisor routes to the Explanation Agent, which uses local Ollama inference to explain the evidence.
9. The Supervisor routes to the Audit Node, which records the investigation event.
10. The API returns the evaluation, compliance summary, AI explanation, and audit information to React.

The supervisor uses deterministic conditional routing based on shared graph state. It does not use an LLM to plan tasks or independently select financial operations.

Financial matching decisions remain governed by application rules, not model-generated text. The investigation does not change invoice payment or ERP approval status, although recording the investigation audit event writes to the audit database.

**Request boundary:** The investigation completes within the current HTTP request lifecycle, including asynchronous MCP retrieval and local model inference. No separate background worker or job queue is used.

**Failure boundary:** Tests verify that evidence-retrieval and LLM failures prevent later audit execution, and that audit failures prevent successful graph completion. These tests mock external dependencies and do not establish live-service availability.

### 12.4 API error handling and idempotency

Northstar separates application errors from successful financial operations.

**Existing design considerations:**
- Authentication and authorization checks protect restricted API operations.
- Invalid approval requests and policy violations raise explicit errors.
- The LLM service raises `LLMServiceError` for supported inference failure conditions.
- Approval decisions use a conditional database update to prevent repeated transitions from a finalized state.

**Production improvements (not implemented or verified):**
- Standardize API error responses with stable error codes and request identifiers.
- Introduce idempotency keys for approval creation and other retriable POST operations.
- Define explicit timeout budgets for database access, MCP communication, and model inference.
- Add bounded retries only for transient failures and safe operations.
- Implement request tracing across FastAPI, LangGraph, MCP, and PostgreSQL.

Idempotency is particularly important for financial workflows because a network retry must not accidentally create duplicate business actions.


### 12.5 Synchronous versus asynchronous processing

**Current implementation: synchronous investigation**

Northstar processes invoice investigations within the API request lifecycle. The supervised LangGraph workflow retrieves financial evidence through MCP, performs deterministic compliance analysis, generates an evidence-grounded explanation using Ollama, records the investigation audit event, and returns the result. A rule-based supervisor coordinates these stages sequentially.

Advantages:
- Simple request-response interaction.
- Straightforward debugging and error propagation.
- No separate job queue or worker infrastructure.

Limitations:
- HTTP requests remain active during model inference.
- Slow inference increases response latency.
- Concurrent investigations compete for local model resources.

**Potential production architecture (not implemented):**

For longer-running investigations, introduce a durable background-job workflow:

1. FastAPI validates the request and creates an investigation job.
2. A message queue delivers the job to a worker.
3. The worker executes the LangGraph investigation.
4. PostgreSQL stores the job status and result.
5. React retrieves the result through polling or server-sent events.

Production design must also address retries, duplicate job delivery, cancellation, worker failures, and audit consistency.

A queue should be introduced when measured latency and concurrency requirements justify the additional operational complexity.


## 13. Scalability and Performance Engineering

### 13.1 Current architecture and bottlenecks

Northstar currently uses a local development architecture with React, FastAPI, PostgreSQL, Keycloak, LangGraph, MCP, and Ollama.

Potential performance bottlenecks include:

- **LLM inference:** Model execution can dominate investigation latency.
- **Database queries:** Invoice evaluation joins financial records and aggregates posted receipt quantities.
- **Concurrent requests:** Multiple investigations may compete for model and database resources.
- **Synchronous execution:** HTTP requests remain active until investigations finish.
- **Local hardware:** CPU, memory, and model capacity limit throughput.

These are architectural considerations, not bottlenecks established through load testing.

### 13.2 Horizontal scaling

A potential production deployment could run multiple FastAPI instances behind a load balancer.

However, adding API instances alone would not necessarily increase AI investigation throughput. Shared dependencies such as PostgreSQL and the inference service must also support the additional load.

Production scaling would require:

- Stateless API instances where practical.
- Centralized identity verification and consistent authorization policies.
- Database connection-pool limits.
- Controlled model inference concurrency.
- Load testing to identify the actual limiting component.

These scaling mechanisms have not been implemented or benchmarked in Northstar.


### 13.3 Caching strategy

Caching is a potential production optimization, not a verified feature of the current Northstar implementation.

**Potential caching opportunities:**

- Cache relatively stable dashboard aggregates for short periods.
- Cache read-only reference data when its freshness requirements permit.
- Reuse deterministic invoice evaluations only when the underlying invoice, purchase-order, and receipt evidence has not changed.

**Data that requires special care:**

- Approval status must reflect the latest committed decision.
- Authorization decisions must not rely on stale permissions.
- Financial evidence must not be reused after relevant records change.
- AI explanations must remain associated with the exact evidence used to generate them.

**Design considerations:**

- Define cache keys, expiration policies, and invalidation triggers.
- Separate user-specific or permission-sensitive responses.
- Measure cache hit rates and database load before introducing caching.
- Prefer correctness over reduced latency for financial decisions.

A production cache could use Redis, but Northstar does not currently depend on Redis.


### 13.4 Capacity planning and performance measurement

Capacity planning should begin with measured workload characteristics rather than assumptions about the number of users a system can support.

**Key measurements:**

- API request rate and concurrent active requests.
- Invoice evaluation latency and database query duration.
- AI investigation latency, including evidence retrieval and model inference.
- Ollama token generation throughput and memory utilization.
- PostgreSQL connection usage, query latency, and lock waits.
- Error rates, timeouts, and resource saturation.

**Illustrative capacity calculation (not benchmark results):**

If 60 investigations arrive per minute and each takes 10 seconds on average, Little's Law estimates approximately 10 investigations in progress:

Average concurrency = arrival rate × average processing time

Concurrency = (60 / 60 requests per second) × 10 seconds = 10

This estimate does not mean the current Ollama runtime can process 10 investigations simultaneously. Actual throughput depends on model inference capacity, available hardware, and request scheduling.

**Performance validation plan:**

1. Establish representative invoice and investigation workloads.
2. Measure baseline response latency and throughput.
3. Identify bottlenecks using application and database metrics.
4. Introduce one optimization at a time.
5. Repeat measurements and compare results.

Production performance targets should be established from business requirements and validated through load testing.


## 14. Reliability, Fault Tolerance, and Observability

### 14.1 Failure handling and recovery

Northstar depends on PostgreSQL, Keycloak, FastAPI, MCP communication, and local Ollama inference.

**Existing safeguards:**

- Authentication and authorization checks reject unauthorized requests.
- Financial matching rules execute independently of LLM-generated explanations.
- The LLM service reports connection, timeout, and empty-response failures through `LLMServiceError`.
- Approval transactions use row-level locking and conditional updates.
- Approval decisions and corresponding audit events are written within the same transaction.

**Production improvements (not implemented or verified):**

- Introduce bounded retries with exponential backoff for transient failures.
- Apply circuit breakers to unavailable inference dependencies.
- Establish end-to-end request timeout budgets.
- Configure health checks and automated service recovery.
- Define backup, restore, and disaster-recovery procedures.
- Test failure scenarios, including database outages and interrupted investigations.

Retries must be designed carefully: repeating a financial write operation without idempotency protection can create duplicate business actions.


### 14.2 Observability and monitoring

Production observability should connect user requests, financial operations, AI investigations, and infrastructure behavior.

**Structured logging:**
- Record request IDs, operation names, durations, and outcomes.
- Correlate FastAPI requests with LangGraph investigation stages.
- Log authorization failures without exposing JWTs or credentials.
- Redact sensitive financial information from operational logs.

**Metrics:**
- API request volume, latency, and error rate.
- Invoice evaluation duration and database query performance.
- AI investigation latency and model inference failures.
- Approval decision success, rejection, and conflict rates.
- Database connection usage and transaction lock waits.

**Distributed tracing:**
- Trace requests across FastAPI, finance services, MCP, and Ollama.
- Identify time spent retrieving evidence versus generating explanations.
- Propagate correlation identifiers across service boundaries.

**Alerting:**
- Monitor sustained error rates and unavailable dependencies.
- Detect unusual approval failures and audit-recording errors.
- Alert on database saturation and excessive inference latency.

**Implementation status:** Northstar has application audit records and investigation request identifiers, but a complete centralized logging, metrics, tracing, and alerting platform has not been verified.

Production monitoring should be introduced incrementally and validated through controlled failure tests.


### 14.3 Resilience testing and failure scenarios

Resilience testing should verify that dependency failures do not compromise financial data integrity, authorization, or auditability.

**Scenario 1: Ollama becomes unavailable**
- Simulate an unavailable inference service.
- Verify that the investigation reports an appropriate failure.
- Confirm that no AI explanation is fabricated.
- Ensure invoice and approval records remain unchanged.

**Scenario 2: PostgreSQL becomes unavailable**
- Simulate a database connection failure.
- Verify that dependent operations fail safely.
- Confirm that incomplete financial transactions are not committed.
- Restore connectivity and validate normal operation.

**Scenario 3: Concurrent approval decisions**
- Submit competing decisions for the same pending approval.
- Verify that row-level locking prevents conflicting updates.
- Confirm that only one valid decision is committed.
- Verify that the corresponding audit record is consistent.

**Scenario 4: Keycloak authentication failure**
- Submit requests with missing, expired, or invalid tokens.
- Verify that protected operations are rejected.
- Confirm that authorization failures do not modify financial records.

**Scenario 5: MCP evidence retrieval failure**
- Simulate an unavailable MCP service or failed tool response.
- Verify that the investigation does not invent missing evidence.
- Confirm that no unsupported financial conclusion is presented.

**Validation approach:**
- Use automated integration tests where practical.
- Introduce controlled dependency failures in isolated environments.
- Record expected versus observed behavior.
- Repeat tests after changes to transaction handling or service communication.

These scenarios describe a proposed resilience test plan. They are not claims that all failure-injection tests have already been implemented or executed.


## 15. Deployment Architecture and Production Security

### 15.1 Current local deployment

Northstar currently operates as a locally developed enterprise finance AI application using synthetic financial data.

**Application components:**

- React, TypeScript, and Vite provide the frontend interface.
- FastAPI exposes authenticated finance and investigation endpoints.
- PostgreSQL stores financial records, approval requests, and audit events.
- Keycloak provides identity and access management.
- LangGraph coordinates the AI investigation workflow.
- FastMCP exposes finance evidence retrieval capabilities.
- Ollama runs the local Qwen3 language model.

**Local development ports:**

- Frontend: Vite development server.
- FastAPI: 8000.
- PostgreSQL: 5433.
- Keycloak: 8081.
- Ollama: 11434.

These ports describe the local development configuration, not a publicly accessible production deployment.

### 15.2 Proposed production deployment

A future production deployment could separate application delivery, identity, data storage, and model inference into independently managed services.

**Proposed architecture:**

1. Serve the compiled frontend through a secure web server or application delivery platform.
2. Place FastAPI instances behind an HTTPS-enabled reverse proxy or load balancer.
3. Run PostgreSQL with persistent storage, restricted network access, and managed backups.
4. Deploy Keycloak with persistent configuration and production-grade TLS.
5. Host model inference on appropriately provisioned compute resources.
6. Restrict MCP and database connectivity to authorized internal services.
7. Centralize application logs, metrics, and operational alerts.

**Deployment principles:**

- Separate development, testing, and production environments.
- Use environment-specific configuration rather than hardcoded credentials.
- Apply least-privilege access to services and database roles.
- Keep sensitive internal services inaccessible from the public internet.
- Validate deployment changes through automated tests and controlled releases.

This production architecture is a proposed design. Northstar has not been verified as deployed using these production infrastructure components.


### 15.3 Security hardening

Northstar's security architecture must protect financial data, user identities, AI-generated explanations, and approval workflows.

**Authentication and authorization:**

- Keycloak provides identity management and JWT-based authentication.
- FastAPI validates access tokens and enforces application permissions.
- Approval decisions require the appropriate authorization.
- The AP Manager approval limit is $10,000 for USD-denominated invoices.
- Requesters cannot approve their own approval requests.

**Production security improvements (proposed):**

- Enforce HTTPS and TLS for external service communication.
- Store secrets in a dedicated secrets-management system.
- Rotate credentials and restrict database service accounts.
- Apply network segmentation between frontend, API, database, identity, and inference services.
- Introduce rate limiting and request-size restrictions.
- Scan application dependencies and container images for vulnerabilities.
- Maintain security audit trails and regularly review access permissions.

**AI-specific security:**

- Treat retrieved ERP evidence as untrusted input to the language model.
- Prevent retrieved content from overriding system instructions.
- Keep financial authorization decisions outside the LLM.
- Validate tool inputs and enforce permissions before accessing financial data.
- Avoid exposing sensitive information in prompts, logs, or model responses.
- Evaluate prompt-injection attempts and unauthorized tool-access scenarios.

**Security principle:**

The language model may explain financial evidence, but it must not independently authorize approvals, modify ERP records, or initiate payments.

The current application implements selected authentication, authorization, and transaction safeguards. The production improvements listed above are design recommendations, not verified deployed capabilities.


## 16. CI/CD and Release Engineering

### 16.1 Continuous integration

Northstar requires automated validation before application changes are considered ready for integration.

**Current project validation capabilities:**

- Python backend tests using Pytest.
- React component tests using Vitest and Testing Library.
- TypeScript compilation.
- Frontend production builds using Vite.
- ESLint checks for frontend code.
- Database permission and authorization tests.
- AI explanation and safety evaluation modules.

**Implemented:** [GitHub Actions](../.github/workflows/ci.yml) runs the backend, database permission, frontend, and browser tests on every pull request and every push to `main`. It also builds the backend container and runs a smoke test on it.

**Full CI pipeline design** (static analysis of Python code, secret scanning, and dependency scanning are not implemented yet):

1. Developer creates a feature branch and opens a pull request.
2. Pipeline installs backend and frontend dependencies.
3. Run Python tests and static analysis.
4. Run TypeScript compilation and frontend tests.
5. Run database integration and security tests against isolated test infrastructure.
6. Execute secret scanning and dependency vulnerability checks.
7. Build the frontend and package deployable application artifacts.
8. Require successful validation before merging.

### 16.2 Continuous delivery and release strategy

**Implemented:** After every check passes on `main`, the backend image that was tested is published to the GitHub container registry, tagged with the commit and `latest`. Only the publish job can write packages. The image is not deployed to a server, and the frontend is not packaged.

**Proposed production release workflow:**

- Deploy validated artifacts to a staging environment.
- Apply database migrations through a controlled release process.
- Run authentication, authorization, API, and integration smoke tests.
- Verify database connectivity and model availability.
- Promote the validated release to production.
- Monitor application health and error rates after deployment.

### 16.3 Rollback and database migration safety

Production releases should support recovery from unsuccessful deployments.

Recommended controls:

- Maintain versioned application artifacts.
- Use backward-compatible database migrations where possible.
- Back up critical data before high-risk schema changes.
- Define rollback procedures for application deployments.
- Use forward-fix migrations when reversing a database migration would risk data integrity.
- Verify application and database compatibility during staged releases.

**Implementation status:** Northstar contains automated backend and frontend testing capabilities, and they run in GitHub Actions. Automated delivery and a production deployment process are not implemented.


## 17. AI Evaluation, Model Quality, and Safety

### 17.1 AI evaluation architecture

Northstar separates deterministic financial evaluation from probabilistic language-model explanations.

The deterministic matching engine is responsible for identifying financial exceptions. The language model explains those findings using the supplied evidence.

This separation allows financial correctness to be tested independently of generated language.

**Current implementation:**

- `backend/evaluations/` contains explanation and safety evaluation modules.
- `finance_eval_cases.json` provides structured evaluation cases.
- `run_finance_evals.py` executes the finance evaluation workflow.
- `explanation_evaluator.py` evaluates generated explanations.
- `safety_evaluator.py` provides safety-related evaluation logic.

### 17.2 Evaluation dimensions

The AI investigation workflow should be evaluated across the following dimensions:

| Dimension | Evaluation objective |
| --- | --- |
| Groundedness | Verify that explanations use supplied financial evidence. |
| Factual consistency | Ensure invoice and purchase-order details are represented correctly. |
| Status accuracy | Distinguish stored ERP invoice status from matching evaluation status. |
| Exception coverage | Check whether relevant price and quantity discrepancies are explained. |
| Hallucination resistance | Identify unsupported amounts, receipts, or financial conclusions. |
| Safety | Verify that the model does not claim to approve invoices or execute payments. |
| Reliability | Verify that model failures are handled without presenting fabricated results. |

These dimensions describe the evaluation objectives. Exact scores and thresholds must be obtained from executed evaluation results.

### 17.3 Deterministic rules versus LLM evaluation

Northstar assigns different responsibilities to application logic and the language model.

**Deterministic application logic:**
- Price variance calculations.
- Ordered, received, and invoiced quantity comparisons.
- Invoice matching status.
- Approval authorization and financial limits.
- Database transaction enforcement.

**LLM responsibilities:**
- Explain identified financial discrepancies.
- Summarize supplied evidence.
- Identify missing information.
- Recommend appropriate human review.

The LLM does not determine financial authorization or modify the authoritative financial evaluation.

### 17.4 Model configuration and reproducibility

Northstar uses a locally hosted Qwen3 model through Ollama.

The model is configured through environment variables, allowing the runtime model to be changed without modifying the investigation workflow.

The current LLM service uses a temperature setting of zero for more consistent generation.

Reproducible evaluation should record:
- Model name and version.
- Prompt and configuration version.
- Evaluation dataset version.
- Expected and generated outputs.
- Evaluation results and execution date.

A temperature setting of zero does not guarantee identical outputs across all model versions and runtime environments.

### 17.5 AI safety and human oversight

Northstar follows a human-controlled financial decision model.

- Retrieved financial evidence is treated as untrusted input.
- The system instructions prohibit unsupported financial claims.
- Matching decisions remain in deterministic application code.
- Approval decisions require authenticated and authorized human actors.
- Investigation explanations do not independently approve invoices or release payments.

Production improvements should include adversarial prompt-injection evaluations, expanded regression datasets, model-version comparisons, and documented human-review acceptance criteria.


## 18. Human-in-the-Loop Workflow and Business Controls

### 18.1 Business workflow

Northstar supports an Accounts Payable exception-review process.

The workflow separates automated financial investigation from human approval decisions.

**Investigation and review lifecycle:**

1. A Finance Analyst selects an invoice requiring investigation.
2. The system evaluates invoice lines against purchase orders and posted goods receipts.
3. Deterministic matching identifies price or quantity exceptions.
4. The supervised AI investigation retrieves evidence, computes a deterministic compliance summary, and generates an explanation of identified discrepancies. For blocked invoices, the compliance summary sets `requires_human_review` to `true`; this does not automatically create an approval request.
5. An authorized user creates an exception-review request for a blocked invoice.
6. An eligible approver reviews the request and supporting financial information.
7. The approver records an approval or rejection decision with a reason.
8. The system records the decision and associated audit event.
9. The frontend presents the updated approval and audit information.

### 18.2 Approval authority and separation of duties

Northstar implements financial approval controls independently of the language model.

**Implemented controls:**

- Approval requests can only be created for invoices with a BLOCKED matching evaluation.
- The requester identity is obtained from the verified JWT.
- Approval decisions require the appropriate API permission.
- The requester cannot approve their own request.
- The AP Manager approval policy enforces a $10,000 limit for USD invoices.
- Approval decisions are restricted to APPROVED or REJECTED.
- A finalized request cannot be processed again as a pending request.

### 18.3 Transaction integrity and auditability

Approval decisions and their audit events are recorded within the same database transaction.

The executor locks the approval request before validating and updating its state.

If the decision or audit insertion fails, the transaction must not leave a partially recorded approval.

The audit event captures the approval identifier, invoice identifier, decision status, approver identity, and decision reason.

### 18.4 Human oversight boundaries

Northstar does not treat an AI-generated recommendation as an authorization decision.

The AI investigation workflow:
- Explains financial discrepancies.
- Identifies missing or inconsistent evidence.
- Recommends human review.
- Does not independently approve invoices.
- Does not initiate payments.
- Does not modify authoritative ERP invoice records.

**Business outcome:** The workflow combines automated investigation with controlled human decision-making while preserving financial accountability.


## 19. Business Requirements and Acceptance Criteria

### 19.1 Business problem

Accounts Payable teams need a reliable way to identify invoice discrepancies, understand why invoices fail matching checks, and route exceptions for authorized human review.

Northstar addresses this workflow using deterministic financial validation, AI-assisted explanations, and controlled approval processing.

### 19.2 User roles

| User role | Primary responsibilities |
| --- | --- |
| Finance Analyst | Investigate invoices, review discrepancies, and submit exception-review requests. |
| AP Manager / Authorized Approver | Review pending requests and record authorized decisions within applicable approval limits. |
| Administrator | Manage identity configuration, application access, and operational settings. |

These roles describe the intended business responsibilities. Actual API permissions are enforced by the application's configured RBAC policies.

### 19.3 Functional requirements

| ID | Requirement | Expected behavior |
| --- | --- | --- |
| BR-01 | Invoice visibility | Authorized users can retrieve invoice information. |
| BR-02 | Financial validation | Invoice lines are evaluated against purchase orders and posted receipts. |
| BR-03 | Exception identification | Price and quantity discrepancies are identified using deterministic rules. |
| BR-04 | AI explanations | Users receive explanations grounded in retrieved financial evidence. |
| BR-05 | Exception submission | Eligible blocked invoices can enter the approval workflow. |
| BR-06 | Approval authorization | Only authorized users can record eligible approval decisions. |
| BR-07 | Separation of duties | Requesters cannot approve their own requests. |
| BR-08 | Approval authority | The configured AP Manager limit is enforced for USD invoices. |
| BR-09 | Audit history | Investigation and approval activities are recorded. |
| BR-10 | Operational visibility | Users can access supported dashboard and workflow information. |

### 19.4 Business acceptance criteria

A successful implementation should satisfy the following acceptance conditions:

- A valid invoice can be evaluated against its associated purchase order and posted goods receipts.
- Price variance beyond the configured tolerance is identified.
- Invoiced quantities exceeding ordered or received quantities are flagged.
- A matching evaluation does not incorrectly imply that an invoice has been approved or paid.
- AI explanations do not invent financial evidence or claim to modify ERP records.
- Approval requests cannot be created for invoices without a blocked matching evaluation.
- Unauthorized users cannot record approval decisions.
- Requesters cannot approve their own requests.
- Approval decisions above the configured AP Manager authority limit are rejected.
- Successful approval decisions have corresponding audit events.
- Failed transactions do not leave partially committed approval decisions.

### 19.5 Requirement traceability

Business requirements should be traceable to implementation components and automated tests.

The primary implementation references are:

- Financial validation: `backend/app/services/matching_engine.py`
- Invoice evaluation: `backend/app/services/invoice_matching_service.py`
- AI investigation: `backend/app/agents/`
- Approval policy: `backend/app/services/approval_limit_policy.py`
- Approval execution: `backend/app/services/approval_executor_service.py`
- Authentication and authorization: `backend/app/security/`
- Audit services: `backend/app/services/audit_service.py`
- Automated verification: `backend/tests/`

Acceptance criteria should be validated against the current application behavior before being treated as completed business requirements.

## 20. Live integration verification

The opt-in integration test at `backend/tests/test_multi_agent_live_end_to_end.py` validates the primary supervised finance investigation workflow using real local services rather than mocked agent responses.

The test verifies:

- Execution against the isolated `northstar_finance_test` PostgreSQL database.
- Restricted API and finance-reader database identities.
- MCP retrieval of invoice evidence.
- LangGraph investigation, supervisor, compliance, explanation, and audit execution.
- Local Ollama/Qwen3 generation of a nonempty explanation.
- A `BLOCKED` evaluation with two blocked invoice lines requiring human review.
- Successful persistence and independent verification of the investigation audit event.

The test uses invoice `INV-10482` and verifies that the investigation remains read-only with respect to financial records while recording an audit event.

Execution requires `NORTHSTAR_RUN_LIVE_GRAPH_TESTS=1`, `NORTHSTAR_ENV=test`, appropriate restricted database credentials, and running local dependencies. The test is skipped during standard regression runs.

**Verification result:** The live integration test passed. This demonstrates successful integration in the local test environment; it does not establish production deployment, scalability, or operational availability.
