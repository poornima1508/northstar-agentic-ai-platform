# Northstar Finance Intelligence

**Enterprise Finance AI Investigation Platform**

Northstar Finance Intelligence is an AI-powered finance investigation platform designed to help enterprise finance teams identify invoice discrepancies, evaluate financial evidence, and generate explainable investigation results while maintaining strict security, authorization, and audit controls.

The platform combines deterministic finance validation, agentic AI orchestration, Model Context Protocol (MCP), and enterprise authentication to deliver secure, auditable finance investigations.

## 1. Problem Statement

Enterprise finance teams frequently deal with invoice discrepancies, purchase order mismatches, receipt shortages, and manual investigation processes.

Traditional workflows require finance analysts to manually examine financial records, identify exceptions, and document investigation outcomes.

Northstar addresses this problem by introducing an AI-powered investigation workflow that:

- Evaluates invoice and purchase order evidence.
- Identifies financial discrepancies and exceptions.
- Generates AI-powered explanations.
- Enforces authenticated access and role-based permissions.
- Records investigation activities in PostgreSQL.
- Preserves human oversight over financial decisions.

**Core principle:** AI can investigate and explain financial exceptions, but it cannot independently approve invoices or modify financial transaction records.

## 2. Technology Stack

| Layer | Technologies |
|---|---|
| Backend | Python, FastAPI |
| AI Orchestration | LangGraph |
| Agent Communication | FastMCP, MCP |
| LLM | Ollama, Qwen3 |
| Database | PostgreSQL, Psycopg |
| Authentication | Keycloak, JWT, OIDC |
| Validation | Pydantic |
| Testing | Pytest |
| Infrastructure | Podman |
| Version Control | Git |

## 3. System Architecture

```text
             Authenticated Finance User
                       |
                       v
               Keycloak Authentication
                       |
                       v
                FastAPI Backend
                       |
                JWT + RBAC Checks
                       |
                       v
             LangGraph Investigation
                    Workflow
                       |
              +--------+--------+
              |                 |
              v                 v
         MCP Finance        Ollama / Qwen3
         Evaluation Tool    AI Explanation
              |                 |
              v                 |
          PostgreSQL            |
          Finance Evidence      |
              |                 |
              +--------+--------+
                       |
                       v
              Investigation Audit
                       |
                       v
              PostgreSQL Audit Log
                       |
                       v
               API Investigation
                    Response
```

## 4. Core Features

### AI Finance Investigation

- Invoice evidence retrieval through MCP.
- Deterministic invoice evaluation.
- AI-generated investigation explanations.
- LangGraph-based workflow orchestration.
- Local LLM execution using Qwen3 through Ollama.

### Enterprise Security

- Keycloak authentication using OpenID Connect.
- JWT signature verification.
- Issuer, audience, and expiration validation.
- Role-based API authorization.
- Restricted database credentials.
- Separate approval execution permissions.

### Audit and Governance

- Investigation audit event creation.
- Authenticated user attribution.
- Actor type tracking.
- Request ID correlation.
- Read-only investigation workflow.
- Safe error handling without exposing internal details.

### Reliability and Testing

- API authentication and authorization tests.
- Investigation workflow tests.
- Audit integration tests.
- Database permission tests.
- Failure-path regression tests.
- Keycloak integration testing.

## 5. Investigation Workflow

The investigation process follows these stages:

1. **Authentication:** Verify the user's identity through Keycloak.
2. **Authorization:** Confirm the user has permission to initiate an investigation.
3. **Evidence Retrieval:** Retrieve invoice evidence through the MCP finance tools.
4. **Evaluation:** Evaluate financial records and identify discrepancies.
5. **AI Explanation:** Generate a human-readable explanation using Qwen3.
6. **Audit Logging:** Record the investigation event with actor identity and request ID.
7. **API Response:** Return the investigation result and audit reference.

An investigation failure prevents successful completion of the workflow and produces a safe API error response.

## 6. Example Investigation

**Invoice ID:** INV-10482

Example investigation outcomes:

- ERP invoice status: DRAFT
- Evaluation status: BLOCKED
- AI explanation: Human review required.
- Investigation mode: Read-only

The evaluation status is separate from the underlying ERP invoice status. The investigation does not automatically change the invoice's financial state.

## 7. API Endpoint

### Run Invoice Investigation

```http
POST /api/v1/invoices/{invoice_id}/investigations
Authorization: Bearer <access_token>
```

Example:

```http
POST /api/v1/invoices/INV-10482/investigations
```

A successful response includes:

- Invoice ID
- Financial evaluation
- AI explanation
- Model identifier
- Read-only indicator
- Audit event ID
- Request ID

The API also returns an `X-Request-ID` response header for request tracing.

### Health Check

```http
GET /health
```

## 8. Project Structure

```text
enterprise-finance-ai-agent/
|
+-- backend/
|   +-- app/
|   |   +-- agents/
|   |   +-- mcp/
|   |   +-- security/
|   |   +-- services/
|   |   +-- tools/
|   |   +-- main.py
|   |
|   +-- evaluations/
|   +-- tests/
|
+-- db/
|   +-- migrations/
|   +-- seeds/
|   +-- tests/
|
+-- docs/
|   +-- security/
|
+-- scripts/
|   +-- keycloak_login_test.py
|   +-- keycloak_investigation_test.py
|   +-- run_keycloak_isolated_test.py
|
+-- requirements.txt
+-- .env.example
+-- pytest.ini
+-- README.md
```

## 9. Local Development Setup

### Prerequisites

- Python 3.14
- PostgreSQL
- Keycloak
- Ollama
- Podman

### Step 1: Clone the Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd enterprise-finance-ai-agent
```

### Step 2: Create a Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 3: Install Dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

```bash
cp .env.example .env
```

Update the local configuration with the appropriate database credentials and Keycloak settings.

Never commit `.env`, passwords, or authentication tokens.

### Step 5: Start the Required Services

Configure and start PostgreSQL, Keycloak, and Ollama using the project's local development configuration.

The current local environment uses:

- PostgreSQL: Port 5433
- Keycloak: Port 8081
- Ollama: Port 11434

Pull the configured model:

```bash
ollama pull qwen3:4b-q4_K_M
```

Ensure that the required database migrations, seed data, permissions, and Keycloak configuration are prepared.

### Step 6: Start the FastAPI Application

From the repository root:

```bash
PYTHONPATH="$PWD" uvicorn backend.app.main:app --reload
```

API documentation:

http://127.0.0.1:8000/docs

## 10. Running Tests

Run the complete automated test suite:

```bash
PYTHONPATH="$PWD" python -m pytest -q
```

The latest recorded regression run completed with:

- 152 tests passed.
- 1 test skipped.
- 0 test failures.

The repository also includes dedicated Keycloak integration scripts under `scripts/`.

Integration tests require the appropriate local services, credentials, and isolated test database.

Never run database-writing integration tests against production data.

## 11. Security Documentation

Additional security design documentation is available under:

```text
docs/security/
```

The application follows a security-first approach with authenticated access, restricted database permissions, controlled AI tool execution, and auditable investigation workflows.

## 12. Future Enhancements

Planned development areas:

- React and TypeScript enterprise frontend.
- Interactive finance investigation dashboard.
- Invoice exception review interface.
- Human approval and decision workflows.
- Audit history visualization.
- Production deployment and observability.
- Expanded agent evaluation and monitoring.

## 13. Project Objective

Northstar Finance Intelligence demonstrates how AI agents can be integrated into enterprise financial workflows without sacrificing security, governance, reliability, or human oversight.

The project focuses on building practical, explainable, and auditable AI systems that solve real enterprise problems.

---

**Northstar Finance Intelligence | Enterprise AI Engineering Portfolio Project**