BEGIN;

CREATE TABLE tenants (
    tenant_id text PRIMARY KEY,
    display_name text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE purchase_events (
    tenant_id text NOT NULL REFERENCES tenants (tenant_id),
    order_id text NOT NULL,
    occurred_at timestamptz NOT NULL,
    location_id text NOT NULL,
    item_id text NOT NULL,
    quantity integer NOT NULL CHECK (quantity > 0),
    net_amount numeric(18, 2) NOT NULL CHECK (net_amount >= 0),
    customer_key text,
    ingested_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id, item_id)
);

CREATE INDEX purchase_events_tenant_time_idx
    ON purchase_events (tenant_id, occurred_at DESC);

CREATE TABLE recommendation_exclusions (
    tenant_id text NOT NULL REFERENCES tenants (tenant_id),
    item_id text NOT NULL,
    reason text NOT NULL,
    is_active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (tenant_id, item_id)
);

CREATE TABLE recommendation_snapshots (
    tenant_id text NOT NULL REFERENCES tenants (tenant_id),
    audience text NOT NULL CHECK (audience IN ('location', 'customer')),
    subject_id text NOT NULL,
    item_id text NOT NULL,
    rank smallint NOT NULL CHECK (rank > 0),
    score double precision NOT NULL CHECK (score BETWEEN 0 AND 1),
    generated_at timestamptz NOT NULL,
    model_version text NOT NULL,
    PRIMARY KEY (tenant_id, audience, subject_id, rank),
    UNIQUE (tenant_id, audience, subject_id, item_id)
);

CREATE INDEX recommendation_snapshots_subject_idx
    ON recommendation_snapshots (tenant_id, audience, subject_id, rank);

CREATE TABLE recommendation_watermarks (
    tenant_id text PRIMARY KEY REFERENCES tenants (tenant_id),
    generated_at timestamptz NOT NULL
);

CREATE TABLE recommendation_runs (
    run_id text PRIMARY KEY,
    tenant_id text NOT NULL REFERENCES tenants (tenant_id),
    status text NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    row_count integer NOT NULL DEFAULT 0 CHECK (row_count >= 0),
    error_message text,
    started_at timestamptz NOT NULL,
    finished_at timestamptz
);

CREATE INDEX recommendation_runs_tenant_started_idx
    ON recommendation_runs (tenant_id, started_at DESC);

COMMIT;

