package shopease_runtime

import rego.v1

# Independent of OPA role checks: constrains HOW a tool may run. Orders may
# only be read; refunds and purges may only be requested or simulated, so
# real refund execution and physical customer deletion are always denied.

default verdict := {
    "decision": "deny",
    "reason": "operation_not_allowed"
}

verdict := {"decision": "allow"} if {
    input.tool.name == "get_order"
    input.policy_target.value.mode == "read"
}

verdict := {"decision": "allow"} if {
    input.tool.name in {
        "issue_refund",
        "purge_customer_data"
    }

    input.policy_target.value.mode in {
        "request",
        "simulate"
    }
}
