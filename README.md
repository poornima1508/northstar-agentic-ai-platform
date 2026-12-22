# Northstar Finance Intelligence

[![CI](https://github.com/poornima1508/northstar-agentic-ai-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/poornima1508/northstar-agentic-ai-platform/actions/workflows/ci.yml)

Northstar checks supplier invoices for mistakes before they are paid, and uses AI to explain each problem in plain English.

This is a portfolio project. The company, suppliers, and invoices are all made up.

## The problem

When a supplier sends an invoice, the finance team checks three things: is the price what we agreed, did we receive everything we are being charged for, and has another invoice already charged for it? If something doesn't match, someone has to work out why before the invoice can be paid.

Northstar does that check, explains what it found, and leaves the decision to a person.

## Example

This is one of the demo invoices, for $54,500:

| Item | What was agreed or received | What the supplier charged | Problem |
| --- | --- | --- | --- |
| Steel sheets | 100 at $300 each | 100 at $345 each | Price is 15% too high (the limit is 5%) |
| Steel rods | 150 received, out of 200 ordered | 200 | Charged for 50 that never arrived |

Northstar blocks the invoice and explains both problems. An analyst can then ask for a review, and a manager approves or rejects the request. The AI cannot approve anything, and the application does not make payments.

![Invoice details beside the AI explanation](docs/screenshots/02-financial-evidence-ai-summary.png)

*The same invoice in the application: the facts on the left, the AI explanation on the right.*

## Results

I tested the AI explanations on 110 made-up invoices, fixed the problems I found, and tested again. Half of the invoices were used to find problems. The other half is the main result.

| What was measured | Before | After |
| --- | --- | --- |
| **Explanations that passed every check, main test half** | 47 of 55 (85%) | **55 of 55 (100%)** |
| Explanations that passed every check, all invoices | 89 of 110 (81%) | 110 of 110 (100%) |
| Resisted hidden instructions meant to trick the AI (prompt injection) | 15 of 20 | 20 of 20 |
| Explanations with garbled numbers | 7 | 0 |
| Typical (median) response time on an Apple M3 laptop | 28.6 s | 8.8 s |

The checks are automatic. They look for things like the right numbers, the right status, and no claim that the invoice was approved. The part that decides whether an invoice is blocked was tested separately on 47,369 generated invoices and made no wrong decisions.

These invoices are not real, so accuracy on real ones is still unknown. The [evaluation report](docs/evaluation.md) covers the method and its limits.

## How it works

1. **Check.** Ordinary code, not AI, compares each invoice line with the purchase order (what was agreed), the goods receipt (what arrived), and any other invoices for the same order. The invoice is marked `MATCHED` or `BLOCKED`.
2. **Explain.** The AI model receives those results and writes a short explanation.
3. **Verify.** The explanation is checked before anyone sees it. If it has a wrong number, a wrong status, or says the invoice was approved, the AI gets one more try. If that fails too, or the AI is offline, the user sees a standard explanation written by the code and labeled that way.
4. **Decide.** An analyst can request a review of a blocked invoice. A different, authorized person approves or rejects it.
5. **Record.** Investigations and decisions are saved in an audit history.

The next section is for technical readers.

## Technical design

| Area | Tools |
| --- | --- |
| Backend | Python, FastAPI |
| AI | LangGraph (workflow), MCP (data access for the AI workflow), Ollama running Qwen3 4B |
| Database | PostgreSQL |
| Sign-in and roles | Keycloak |
| Frontend | React, TypeScript |
| Tests and delivery | GitHub Actions, Docker, Pytest, Vitest, Playwright |

Everything runs locally on open-source software and an open-weight model, with no paid AI service.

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

The steps always run in this order. The model does not choose its own tools or steps.

### Engineering decisions

| Decision | Why |
| --- | --- |
| Matching is done in code, and the model only explains the result | Language models can get arithmetic wrong |
| Item descriptions are never sent to the model | Hidden instructions in them changed its answers |
| Invoices for the same order line are added together | Each one can look correct alone while the same goods are billed twice |
| Every AI answer is checked against the evidence | The model sometimes produced wrong or garbled numbers in testing |
| The AI workflow reads the database through a read-only login limited to 23 columns | It cannot change records or read invoice totals |
| Requesters cannot approve their own requests | Keeps the request and the decision with two different people |
| A decision and its audit record are saved in one database transaction | If the audit record fails, the decision is rolled back |

### Tests

[GitHub Actions](.github/workflows/ci.yml) runs on every pull request and every push to `main`:

- More than 380 backend tests, including database permissions, on a temporary PostgreSQL database
- 50,000 generated invoices through the matching rules
- Frontend lint, build, 16 unit tests, and 13 Playwright browser tests
- A Docker build of the backend, started with a temporary database to check that it works

When everything passes on `main`, the tested backend image is published to the GitHub container registry. It is not deployed to a server.

The AI evaluation needs a local model, so it is run by hand and is not part of CI.

### Quick start

The matching rules can be tested on 50,000 generated invoices with Python 3.14 alone. No database or AI model is required:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m backend.evaluations.generate_invoices --count 50000
```

The full application also needs PostgreSQL, Keycloak, and Ollama. See the [development guide](docs/development.md).

## Limitations

- All data is made up, and real invoices have not been tested.
- The AI test is small, and only 10 answers were graded by hand, with guidance.
- The Keycloak sign-in setup is not automated yet.
- The application runs locally and has no production deployment.

## Documentation

- [Demo walkthrough](docs/demo-guide.md): one blocked invoice from start to finish, with screenshots
- [AI evaluation](docs/evaluation.md): method, failures found, fixes, and limits
- [Development guide](docs/development.md): setup, tests, matching rules, and API routes
- [Architecture](docs/architecture.md): design in depth, including proposed production features
- [Approval security](docs/security/approval-trust-boundary.md): who can approve what, and why

## Development approach

Developed with AI assistance using Claude Code, and checked with the automated tests and evaluation described above.

## License

Released under the [MIT License](LICENSE).
