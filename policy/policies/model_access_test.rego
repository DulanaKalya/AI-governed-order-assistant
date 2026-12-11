package shopease.model_access_test

import rego.v1
import data.shopease.model_access

trusted := "spiffe://shopease.demo/agent/customer-support"

request(role, risk_tier) := {
    "role": role,
    "spiffe_id": trusted,
    "model": {
        "name": "shopease-support-model",
        "stage": "Production",
        "approval_status": "approved",
        "risk_tier": risk_tier
    }
}

test_support_rep_low_allowed if {
    model_access.allow with input as request("support-rep", "low")
}

test_support_rep_medium_allowed if {
    model_access.allow with input as request("support-rep", "medium")
}

test_support_rep_high_denied if {
    not model_access.allow with input as request("support-rep", "high")
}

test_admin_low_allowed if {
    model_access.allow with input as request("admin", "low")
}

test_admin_medium_allowed if {
    model_access.allow with input as request("admin", "medium")
}

test_admin_high_allowed if {
    model_access.allow with input as request("admin", "high")
}

test_unknown_risk_denied_for_all if {
    not model_access.allow with input as request("admin", "unknown")
    not model_access.allow with input as request("support-rep", "unknown")
}

test_missing_risk_denied if {
    req := object.remove(request("admin", "low"), ["model"])
    not model_access.allow with input as object.union(req, {"model": {
        "name": "shopease-support-model",
        "stage": "Production",
        "approval_status": "approved"
    }})
}

test_unknown_role_denied if {
    not model_access.allow with input as request("guest", "low")
}

test_unapproved_model_denied if {
    req := request("admin", "medium")
    not model_access.allow with input as object.union(
        req, {"model": object.union(req.model, {"approval_status": "pending"})}
    )
}

test_staging_model_denied if {
    req := request("admin", "medium")
    not model_access.allow with input as object.union(
        req, {"model": object.union(req.model, {"stage": "Staging"})}
    )
}

test_other_model_name_denied if {
    req := request("admin", "medium")
    not model_access.allow with input as object.union(
        req, {"model": object.union(req.model, {"name": "other-model"})}
    )
}

test_invalid_workload_denied if {
    not model_access.allow with input as object.union(
        request("admin", "medium"), {"spiffe_id": "spiffe://fake-agent"}
    )
}

test_reason_for_risk_denial if {
    model_access.reason == "role support-rep is not permitted to use high risk models"
        with input as request("support-rep", "high")
}

test_reason_for_invalid_workload if {
    model_access.reason == "untrusted workload identity"
        with input as object.union(
            request("admin", "medium"), {"spiffe_id": "spiffe://fake-agent"}
        )
}
