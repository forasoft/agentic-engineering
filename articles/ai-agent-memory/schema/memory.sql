-- Agent memory on PostgreSQL + pgvector: decisions with a life cycle, not a chat log.
-- Fora Soft, 2026-12-20. MIT licence. Sketch: syntax-checked, not load-tested.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE memory_entry (
    id               bigserial PRIMARY KEY,
    project          text        NOT NULL,
    scope            text        NOT NULL CHECK (scope IN ('project', 'team', 'agent')),
    kind             text        NOT NULL CHECK (kind IN ('decision', 'convention', 'rejected', 'gotcha')),
    body             text        NOT NULL,              -- one fact, one line
    rationale        text,                              -- why; rejected options keep the reason
    source_ref       text        NOT NULL,              -- ticket, PR, ADR or meeting note id
    citations        text[]      NOT NULL DEFAULT '{}', -- path::symbol the entry relies on
    author           text        NOT NULL,              -- agent id or person
    approved_by      text,                              -- NULL = candidate, never loaded
    status           text        NOT NULL DEFAULT 'candidate'
                     CHECK (status IN ('candidate', 'active', 'flagged', 'archived')),
    supersedes       bigint      REFERENCES memory_entry (id),
    created_at       timestamptz NOT NULL DEFAULT now(),
    last_verified_at timestamptz,                       -- citations re-checked against code
    last_used_at     timestamptz,
    expires_at       timestamptz,
    embedding        vector(1024)                       -- dimension of your embedding model
);

CREATE INDEX memory_entry_embedding_idx ON memory_entry USING hnsw (embedding vector_cosine_ops);
CREATE INDEX memory_entry_project_status_idx ON memory_entry (project, status);

-- Every write, approval, flag and expiry, so a poisoned entry can be traced and rolled back.
CREATE TABLE memory_event (
    id         bigserial PRIMARY KEY,
    entry_id   bigint      NOT NULL REFERENCES memory_entry (id),
    action     text        NOT NULL CHECK (action IN ('propose', 'approve', 'use', 'verify_ok',
                                                      'verify_fail', 'flag', 'supersede', 'expire')),
    actor      text        NOT NULL,
    detail     text,
    at         timestamptz NOT NULL DEFAULT now()
);

-- The only thing an agent is allowed to load.
CREATE VIEW memory_loadable AS
SELECT id, project, scope, kind, body, rationale, source_ref, citations
FROM memory_entry
WHERE status = 'active'
  AND approved_by IS NOT NULL
  AND (expires_at IS NULL OR expires_at > now());

-- Nightly: archive entries nobody used or re-verified for 30 days.
-- UPDATE memory_entry SET status = 'archived'
--  WHERE status = 'active' AND coalesce(last_verified_at, created_at) < now() - interval '30 days';
