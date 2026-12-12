CREATE TABLE IF NOT EXISTS governance_audit (
    seq BIGSERIAL PRIMARY KEY,
    payload TEXT NOT NULL,
    previous_hash TEXT NOT NULL,
    event_hash TEXT NOT NULL UNIQUE
);

-- Append-only for the agent: it can add and read events but never update
-- or delete them. (A database superuser still could, which the hash chain
-- makes detectable.)
GRANT SELECT, INSERT ON governance_audit TO agent_app;
GRANT USAGE ON SEQUENCE governance_audit_seq_seq TO agent_app;
