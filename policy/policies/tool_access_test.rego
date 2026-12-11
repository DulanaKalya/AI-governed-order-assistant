
package governance.tool_access_test

import rego.v1
import data.governance.tool_access


test_support_rep_can_get_order if {

    tool_access.allow with input as {
        "subject": {
            "role": "support-rep",
            "spiffe_id": "spiffe://shopease.demo/agent/customer-support"
        },
        "action": "invoke_tool",
        "tool": "get_order"
    }
}


test_support_rep_cannot_delete_customer if {

    not tool_access.allow with input as {
        "subject": {
            "role": "support-rep",
            "spiffe_id": "spiffe://shopease.demo/agent/customer-support"
        },
        "action": "invoke_tool",
        "tool": "purge_customer_data"
    }
}


test_admin_can_delete_customer if {

    tool_access.allow with input as {
        "subject": {
            "role": "admin",
            "spiffe_id": "spiffe://shopease.demo/agent/customer-support"
        },
        "action": "invoke_tool",
        "tool": "purge_customer_data"
    }
}


test_untrusted_workload_denied if {

    not tool_access.allow with input as {
        "subject": {
            "role": "admin",
            "spiffe_id": "spiffe://unknown.demo/fake-agent"
        },
        "action": "invoke_tool",
        "tool": "get_order"
    }
}


test_unknown_tool_denied if {

    not tool_access.allow with input as {
        "subject": {
            "role": "admin",
            "spiffe_id": "spiffe://shopease.demo/agent/customer-support"
        },
        "action": "invoke_tool",
        "tool": "execute_shell"
    }
}
