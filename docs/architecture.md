# ShopEase Architecture

ShopEase wraps a multi-agent customer-support assistant in independent
governance controls. Every request passes the checks below in order, and
each check fails closed: if a control cannot decide, the request stops.

## Request path

```mermaid
flowchart TD
    User[ShopEase employee] --> UI[React dashboard<br/>nginx, same-origin /api]
    UI -- "Authorization Code + PKCE" --> KC[Keycloak]
    UI --> API[FastAPI agent]

    API --> ID{Identity<br/>Keycloak token + SPIRE workload SVID}
    ID --> GIN{Input guardrails<br/>Guardrails AI}
    GIN --> KS{Kill switch<br/>PostgreSQL state}
    KS --> MA{Model approval<br/>MLflow Production version,<br/>approval + fresh monitoring}
    MA --> MP{Model access<br/>OPA risk tier vs role}
    MP --> SUP[LangGraph supervisor<br/>routes with the approved LLM]
    SUP --> RP{Agent access<br/>OPA route policy}

    RP --> OA[Order agent]
    RP --> BA[Billing agent]
    RP --> AA[Admin agent]

    OA & BA & AA --> TP{Tool access<br/>OPA tool policy}
    TP --> AGT{Runtime limits<br/>Microsoft AGT}

    AGT --> OM[OpenMetadata PII tags]
    OM --> MASK[Masked order data<br/>PostgreSQL]
    AGT --> HITL[(Approval requests<br/>human review, simulated execution)]

    MASK & HITL --> GOUT{Output guardrails}
    GOUT --> UI

    API -. every governed request .-> AUDIT[(SHA-256 hash-chained<br/>audit log)]
    SUP -. model, tokens, latency<br/>no prompts .-> LF[Langfuse]
```

## Model lifecycle (offline, `model-governance/`)

```mermaid
flowchart LR
    REG[register_model.py<br/>candidates in Staging] --> EVAL[evaluate_models.py<br/>quality, safety, tools, latency]
    EVAL --> GATE{promote_model.py<br/>approval policy thresholds}
    GATE -- eligible + reviewer --> PROD[Production in MLflow]
    GATE -- fails --> BLOCK[Promotion blocked]
    PROD --> MON[monitor_model.py<br/>re-evaluates daily]
    MON -- passes --> PROD
    MON -- fails --> REV[Approval revoked<br/>runtime blocks the model]
    REV -. new evaluation + reapproval .-> GATE
```

## Operations

| Concern | Where |
|---|---|
| Emergency stop | `POST /ops/kill-switch` (admins), enforced before model calls, agent actions and approval reviews |
| Monitoring report | `GET /ops/report` and `python -m agent.operational_monitor` |
| Audit verification | `GET /ops/audit/verify` and `python -m agent.audit` |
| Traces | Langfuse at http://localhost:3000 (self-hosted, separate Compose project) |

The diagrams show logical governance relationships, not every network call.
