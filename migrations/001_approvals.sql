CREATE TABLE IF NOT EXISTS approval_requests (
    id TEXT PRIMARY KEY,
    action TEXT NOT NULL,
    order_id BIGINT,
    requested_by TEXT NOT NULL,
    reviewed_by TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (
            status IN (
                'pending',
                'approved_simulated',
                'rejected'
            )
        ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    reviewed_at TIMESTAMPTZ
);

-- Least privilege: the agent can create and review requests, never delete
-- them or rewrite who requested what.
GRANT SELECT, INSERT ON approval_requests TO agent_app;
GRANT UPDATE (status, reviewed_by, reviewed_at) ON approval_requests TO agent_app;
