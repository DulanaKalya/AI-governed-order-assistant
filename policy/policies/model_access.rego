package shopease.model_access

import rego.v1

# Risk-based model authorization. Project-defined risk tiers:
# GPT-OSS 20B = high, GPT-4o mini = medium. Default deny.

trusted_workload := "spiffe://shopease.demo/agent/customer-support"

allowed_risk_tiers := {
    "support-rep": {"low", "medium"},
    "admin": {"low", "medium", "high"}
}

default allow := false

valid_workload if {
    input.spiffe_id == trusted_workload
}

valid_model if {
    input.model.name == "shopease-support-model"
    input.model.stage == "Production"
    input.model.approval_status == "approved"
}

allow if {
    valid_workload
    valid_model
    input.model.risk_tier in allowed_risk_tiers[input.role]
}

reason := "allowed" if {
    allow
} else := "untrusted workload identity" if {
    not valid_workload
} else := "model is not an approved production model" if {
    not valid_model
} else := sprintf(
    "role %v is not permitted to use %v risk models",
    [object.get(input, "role", "none"), object.get(input.model, "risk_tier", "unknown")]
)

decision := {
    "allow": allow,
    "reason": reason
}
