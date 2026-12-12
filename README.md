# ShopEase — AI Governance Platform

An end-to-end AI governance prototype for a multi-agent e-commerce
customer-support assistant. Every request passes identity, content, model,
policy, runtime and data controls before anything runs, and the dashboard
shows each reply's **control trail**: the checks it passed, or the one that
stopped it.

All customer data is synthetic. Refunds and customer deletion are simulated.

## Key features

- **Identity:** Keycloak (Authorization Code + PKCE in the browser) and SPIFFE/SPIRE workload identity.
- **Authorization:** OPA/Rego for tool access, data access, agent routing and risk-based model access.
- **Data governance:** OpenMetadata PII classification drives column masking.
- **Model governance:** MLflow registry, automated LLM evaluation, a promotion gate with human approval, continuous monitoring and automatic revocation.
- **Runtime governance:** LangGraph supervisor and specialist agents, Guardrails AI input/output validation, Microsoft Agent Governance Toolkit (ACS) runtime constraints, and persistent human-in-the-loop approvals with separation of duties.
- **Operations:** Langfuse traces (no prompts or customer data leave the agent), a SHA-256 hash-chained audit log, an administrator kill switch and an operational monitoring report.
- **Frontend:** React + TypeScript dashboard with role-based pages for chat, overview, models and approvals.
- **CI:** GitHub Actions runs the backend security tests, OPA policy tests and the dashboard build.

## Screenshots

**Every answer shows the governance checks it passed.** Alice (support
representative) asks about an order: the approved model routes it to the
order agent, and the customer's name and email come back masked.

![Chat answer with the passed-checks chain](docs/screenshots/02-chat-answer.jpg)

**Blocked requests show where the chain broke.** Alice is not allowed to
reach the admin agent, and a prompt injection never reaches the model.

![Blocked requests with the broken chain](docs/screenshots/02-chat-blocked.jpg)

| Governance overview (admin) | Models (admin) |
|---|---|
| ![Overview with kill switch and request outcomes](docs/screenshots/03-overview.jpg) | ![Production model and registered versions](docs/screenshots/04-models.jpg) |

| Human approvals (admin) | Sign-in (Keycloak, PKCE) |
|---|---|
| ![Approvals with separation of duties](docs/screenshots/05-approvals.jpg) | ![Sign-in page](docs/screenshots/01-sign-in.jpg) |

## Architecture

See [System architecture](docs/architecture.md).

## Project structure

```text
config/                  Non-secret configuration (YAML, validated at startup)
  settings.yaml          Agent runtime: model gateway, chat, audit, monitoring
  guardrails.yaml        Prompt-injection and PII patterns
  model-governance/      Model card and approval policy (shared by the
                         offline pipeline and the runtime gateway)
agent/                   FastAPI agent, LangGraph agents, governance clients
dashboard/               React + TypeScript frontend (nginx)
model-governance/        Register, evaluate, promote and monitor LLMs (MLflow)
runtime-governance/agt/  Microsoft AGT runtime policy service
policy/policies/         OPA Rego policies and their tests
data-governance/         PostgreSQL seed data and OpenMetadata PII tagging
identity/                Keycloak realm and SPIRE configuration
migrations/              SQL migrations (approvals, audit log, kill switch)
operations/              Langfuse network overlay
tests/                   End-to-end tests against the running stack
docs/                    Architecture and screenshots
```

## Configuration

Secrets live in `.env` (see `.env.example`). Everything else is in
`config/`:

| File | What it controls |
|---|---|
| `config/settings.yaml` | Evaluation freshness limit, registry timeouts, chat message length, audited endpoints, monitoring window and alert thresholds |
| `config/guardrails.yaml` | Prompt-injection patterns, the email pattern, internal-prompt markers |
| `config/model-governance/model_card.yaml` | The model, its candidate versions and risk tiers; also the only models the runtime may call |
| `config/model-governance/approval_policy.yaml` | Evaluation thresholds the promotion gate enforces |

`agent/config.py` validates these files when the agent starts: an unknown
key, a wrong type, an invalid regex or a mismatched model name stops the
agent instead of silently weakening a control. The folder is mounted into
the containers, so after editing a file restart the agent:

```bash
docker compose restart agent
```

## Technology stack

| Domain | Technologies |
|---|---|
| Identity | Keycloak, SPIFFE/SPIRE |
| Authorization | OPA, Rego |
| Data governance | PostgreSQL, OpenMetadata |
| Model governance | MLflow, OpenAI, Groq |
| Runtime | LangGraph, Guardrails AI, Microsoft AGT |
| Observability | Langfuse |
| Backend | Python 3.11, FastAPI |
| Frontend | React 19, TypeScript, Vite, oidc-client-ts, nginx |
| Deployment | Docker Compose |
| Testing | Pytest, OPA test, GitHub Actions |

## Prerequisites

- Docker Desktop with at least 12 GB of memory for containers (OpenMetadata and Langfuse are the heavy parts)
- Git, and Node.js 24 for frontend development
- An OpenAI and/or Groq API key for model evaluation and live chat

## Getting started

1. **Configure secrets.** Copy `.env.example` to `.env` and fill it in.
2. **Create the shared observability network and start Langfuse** (its own Compose project, cloned next to this repository):
   ```bash
   docker network create shopease-observability
   git clone https://github.com/langfuse/langfuse.git ../langfuse-infra
   # put strong secrets in ../langfuse-infra/.env, then:
   docker compose -f ../langfuse-infra/docker-compose.yml -f operations/langfuse-network.yml up -d
   ```
3. **Configure SPIRE.** Create `identity/spire/agent.conf` from `agent.conf.template` with a join token from the SPIRE server (see *Troubleshooting*).
4. **Start the stack:**
   ```bash
   docker compose up -d --build
   ```
5. **Apply the database migrations:**
   ```bash
   for f in migrations/*.sql; do
     docker compose exec -T app-db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$f"
   done
   ```
6. **Catalogue the data and tag PII** (also grants the OpenMetadata bot its read-only role):
   ```bash
   docker compose exec -e OPENMETADATA_ADMIN_EMAIL=... -e OPENMETADATA_ADMIN_PASSWORD=... \
     agent python data-governance/ingest_and_tag_pii.py
   ```
7. **Register, evaluate and approve a model:**
   ```bash
   docker compose run --rm --build model-governance
   docker compose run --rm model-governance python model-governance/evaluate_models.py
   docker compose run --rm model-governance python model-governance/promote_model.py
   docker compose run --rm model-governance python model-governance/promote_model.py --approve <version> --reviewer governance-admin
   ```
8. **Open the dashboard** at http://localhost:8501 and sign in.

Demo accounts (synthetic data only, local use):

| Username | Password | Role |
|---|---|---|
| alice | alice123 | Support representative |
| bob | bob123 | Administrator |

## Local services

| Service | URL |
|---|---|
| Dashboard | http://localhost:8501 |
| FastAPI docs | http://localhost:8000/docs |
| Keycloak | http://localhost:8080 |
| OPA | http://localhost:8181 |
| OpenMetadata | http://localhost:8585 |
| MLflow | http://localhost:5000 |
| Langfuse | http://localhost:3000 |

All ports are bound to `127.0.0.1`.

## Testing

```bash
# Isolated backend security tests (external services mocked)
docker compose exec agent python -m pytest agent/tests -v

# OPA policy tests
docker run --rm -v "$PWD/policy/policies:/policies:ro" openpolicyagent/opa:0.68.0 test /policies -v

# End-to-end tests against the running stack (live LLM tests need SHOPEASE_RUN_LLM=1)
pip install -r tests/requirements.txt
SHOPEASE_RUN_E2E=1 SHOPEASE_ALICE_PASSWORD=alice123 SHOPEASE_BOB_PASSWORD=bob123 \
  python -m pytest tests/test_e2e.py -v

# Dashboard type check and build
cd dashboard && npm ci && npm run build
```

## Troubleshooting

- **Every request returns 503 "Workload identity unavailable" after the machine was off:**
  the SPIRE agent's single-use join token is spent. Issue a new one and restart the agent:
  ```bash
  docker compose exec spire-server /opt/spire/bin/spire-server token generate \
    -spiffeID spiffe://shopease.demo/agent-node -ttl 600
  # put the token in identity/spire/agent.conf, then:
  docker compose restart spire-agent
  ```
- **Chat returns 503 "Production model blocked: evaluation evidence is older than 48 hours":**
  run `monitor_model.py` (daily) or re-approve the model.

