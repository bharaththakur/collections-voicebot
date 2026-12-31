-- Collections Platform: append-only borrower interaction ledger.
-- Apply with a PostgreSQL role that is not a superuser and does not have BYPASSRLS.
-- Each application transaction must set app.tenant_id before reading or writing.

CREATE TABLE IF NOT EXISTS collections_interaction_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id UUID NOT NULL,
    borrower_ref TEXT NOT NULL,
    loan_ref TEXT,
    call_id TEXT,
    event_type VARCHAR(100) NOT NULL CHECK (length(btrim(event_type)) > 0),
    channel VARCHAR(30) NOT NULL
        CHECK (channel IN ('voice', 'sms', 'email', 'whatsapp', 'agent_console', 'system')),
    direction VARCHAR(20) NOT NULL
        CHECK (direction IN ('inbound', 'outbound', 'internal')),
    actor_type VARCHAR(20) NOT NULL
        CHECK (actor_type IN ('borrower', 'ai_agent', 'human_agent', 'system')),
    actor_ref TEXT,
    outcome VARCHAR(100),
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at TIMESTAMPTZ NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    idempotency_key VARCHAR(200),
    CONSTRAINT uq_collections_interaction_events_tenant_idempotency
        UNIQUE (tenant_id, idempotency_key)
);

CREATE INDEX IF NOT EXISTS ix_collections_interaction_events_borrower_timeline
    ON collections_interaction_events (
        tenant_id, borrower_ref, occurred_at DESC, recorded_at DESC
    );

CREATE INDEX IF NOT EXISTS ix_collections_interaction_events_call
    ON collections_interaction_events (tenant_id, call_id)
    WHERE call_id IS NOT NULL;

ALTER TABLE collections_interaction_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE collections_interaction_events FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS collections_interaction_events_tenant_isolation
    ON collections_interaction_events;

CREATE POLICY collections_interaction_events_tenant_isolation
    ON collections_interaction_events
    USING (
        tenant_id = current_setting('app.tenant_id', true)::uuid
    )
    WITH CHECK (
        tenant_id = current_setting('app.tenant_id', true)::uuid
    );

COMMENT ON TABLE collections_interaction_events IS
    'Append-only interaction history shared across voice agents, human agents, workflows, and channels.';

COMMENT ON COLUMN collections_interaction_events.borrower_ref IS
    'Stable borrower identifier from the tenant lender system; do not store direct PII.';

COMMENT ON COLUMN collections_interaction_events.payload IS
    'Small structured event metadata only; do not store transcripts, secrets, card data, or government identifiers.';
