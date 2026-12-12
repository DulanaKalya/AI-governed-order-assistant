CREATE TABLE IF NOT EXISTS operational_state (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    enabled BOOLEAN NOT NULL,
    updated_by TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO operational_state (
    id, enabled, updated_by
)
VALUES (1, TRUE, 'initialization')
ON CONFLICT (id) DO NOTHING;

-- The agent can read and toggle the single state row, nothing else.
GRANT SELECT ON operational_state TO agent_app;
GRANT UPDATE (enabled, updated_by, updated_at) ON operational_state TO agent_app;
