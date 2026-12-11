
package governance.tool_access

import rego.v1

default allow := false

allowed_tools := {
    "support-rep": {
        "search_orders",
        "get_order",
        "issue_refund",
        "route:order_agent",
        "route:billing_agent"
    },
    "admin": {
        "search_orders",
        "get_order",
        "issue_refund",
        "purge_customer_data",
        "route:order_agent",
        "route:billing_agent",
        "route:admin_agent"
    }
}

trusted_workload if {
    input.subject.spiffe_id == "spiffe://shopease.demo/agent/customer-support"
}

allow if {
    trusted_workload
    input.action == "invoke_tool"
    input.tool in allowed_tools[input.subject.role]
}

default reason := "Role or action is not permitted"

reason := "Access granted" if {
    allow
}

reason := "Untrusted workload identity" if {
    not trusted_workload
}

decision := {
    "allow": allow,
    "reason": reason
}
