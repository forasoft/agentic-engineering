# Self-hosting notes (2026-12-19)

## Paperclip (github.com/paperclipai/paperclip, MIT)
- `npx paperclipai onboard --yes` — needs Node.js >= 24.11 (npm prints EBADENGINE on Node 22).
- Embedded PostgreSQL refused to initialize as root inside a container (EACCES on initdb). Workaround we used:
  run PostgreSQL 16 as the `postgres` user, create database `paperclip`, set in
  `~/.paperclip/instances/default/config.json`: `"database": {"mode": "postgres", "connectionString": "postgres://paperclip@localhost:5433/paperclip"}`,
  then `npx paperclipai run`. Server ready in ~15 s on :3100.
- Telemetry is `enabled: true` in the generated config; we switched it off.
- OpenAPI at `GET /api/openapi.json` (1,193 operations in this version).
- Set prices or the unpriced-usage policy before running subscription-billed models, or a single unpriced event can pause the company.

## Multica (github.com/multica-ai/multica, Apache 2.0 + additional conditions)
- Read LICENSE: free for use inside your organization; a hosted service for third parties or embedding in a sold product needs a commercial license; `server/ee`, `packages/ee` have separate terms.
- Stack: Go API, Next.js 16, PostgreSQL 17 (pgcrypto, pg_trgm). Install: `install.sh --with-server` (Docker + Compose v2), then `multica setup self-host`.
- Each person runs `multica daemon` on the machine where agents should work. Default `MULTICA_DAEMON_MAX_CONCURRENT_TASKS=20`, idle watchdog 2 h.
- Daily anonymous telemetry is on by default: `DO_NOT_TRACK=1` on the API server.
- Security model: a run has the full permissions of the OS user running the daemon; no filesystem sandbox. Run the daemon in a container or as a dedicated user.
- We did not deploy Multica in the cloud sandbox (no Docker there); we run it on real projects.
