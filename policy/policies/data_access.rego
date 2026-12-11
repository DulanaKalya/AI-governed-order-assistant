
package governance.data_access

import rego.v1

default allow := false

allow if {
    input.subject.role in {"support-rep", "admin"}
    input.subject.spiffe_id == "spiffe://shopease.demo/agent/customer-support"
    input.action == "read"
    input.table == "customers"
    is_array(input.columns)
}

mask_columns := sort({
    column.name |
    some column in input.columns
    "PII.Sensitive" in column.tags
})

decision := {
    "allow": allow,
    "mask_columns": mask_columns
}
