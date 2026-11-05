# Component Knowledge Card: `langfuse`

## Purpose

Langfuse provides the observation application (Web and Worker) for AI Agent
development. This component deploys only the application; PostgreSQL, Redis,
ClickHouse, MinIO, and Caddy are independent components.

## Ownership and Scope

- Module directory: `modules/langfuse/`
- Component owner: InfraAI infrastructure maintainers
- Supported operating systems and CPU architectures: Linux `x86_64`
- Dependencies and ordering constraints: deploy `postgresql`, `redis`,
  `clickhouse`, `minio`, and `caddy` from their own modules. Each dependency
  publishes a `connection.env` contract under
  `{{ base_deploy_dir }}/<component>/`; Langfuse never configures those
  services itself.
- Exactly one Langfuse node is allowed in this phase.

## Version and Sources

- Component version: Langfuse 4.72.0.
- Artifact: `langfuse-images-x86_64-4.72.0.tar.gz`.
- SHA-256: `081e5f00f155f12d3763d8056463e07bbef8ea27de7d554316e79b75ea795825`.
- Images: `langfuse/langfuse:4.72.0-subpath` (Web, built with
  `NEXT_PUBLIC_BASE_PATH=/langfuse`) and
  `langfuse/langfuse-worker:4.72.0` (Worker).
- Approved source: Langfuse source tag `v4.72.0` and the official Worker image.
- Integrity check: the archive checksum is recorded in `vars.yaml`, verified
  on the controller by `download.yaml`, and re-verified on the target before
  loading.

Do not record environment addresses, authentication material, or other
sensitive configuration in this card.

## Offline Artifacts

Place `langfuse-images-x86_64-4.72.0.tar.gz` in `download_dir`. It is a
`docker save | gzip` archive loaded with `docker load --input`. The target
creates no network access for installation.

## Deployment Flow

1. `download.yaml` fetches the image archive.
2. `pre_check.yaml` requires one node, a valid domain, `/langfuse` as the base
   path, valid local artifact bytes, all four dependency `connection.env`
   files, all four dependency units active, consistent Caddy entrypoint
   settings (`caddy_http_port`, `caddy_https_port`, `caddy_tls_enabled`), and
   free Web/Worker ports.
3. `install.yaml` creates directories, helpers, Langfuse-owned secrets, the
   non-secret `runtime.env`, application environment files, Web/Worker start
   scripts and units, and the Caddy site snippet under
   `{{ base_deploy_dir }}/caddy/sites.d/langfuse.caddy`.
4. `initialize.yaml` creates Langfuse-owned PostgreSQL role/database,
   ClickHouse user/database/grants, and MinIO bucket/user/policy by reading the
   dependency contracts. ClickHouse grants include the Langfuse database,
   `system.query_log`, and `system.parts` (required by the v4 event
   propagation worker).
5. `start_langfuse.yaml` waits for dependency services and initialization
   markers, starts Web, waits for readiness, then starts Worker.
6. `post_check.yaml` verifies both units, dependency health markers, Web and
   Worker readiness, the HTTP or HTTPS endpoint, and an OTLP root/child trace
   through the Public API.

Configuration:

- Public URL: `<http|https>://<langfuse.domain>[:port]/langfuse`.
- Web listens on `langfuse.web_port` and Worker on `langfuse.worker_port`.
- `NEXTAUTH_URL`, static assets, and health checks include `/langfuse`.
- `LANGFUSE_MIGRATION_V4_ALLOW_PREVIEW_OPT_IN=true` enables the v4 observation
  read API used by the post-check.

Secrets are generated on the target as
`{{ base_deploy_dir }}/langfuse/secrets.env`, mode `0600`, and reused on later
runs. They cover the Langfuse database/ClickHouse users, MinIO application
keys, NextAuth/SALT/encryption material, and initial administrator/API keys.
Dependency administrator credentials remain owned by their components.

## Validation and Operations

- Pre-check: as listed above; any missing dependency contract or inactive
  service fails before a target change.
- Post-check: `systemctl is-active` for both units, dependency TCP/marker
  checks, `probe all`, endpoint validation, and an OTLP trace plus
  `GET /api/public/v2/observations?traceId=...` lookup.
- Service health:
  - Web: `/langfuse/api/public/ready`.
  - Worker: `/api/ready` and `/api/health`.
- Upgrade: only same-version re-entry is supported in this phase. Back up and
  verify PostgreSQL/ClickHouse/MinIO/MinIO data manually before changing the
  Langfuse version; migrations are not reversible by image downgrade.
- Uninstall: disabled by default. When enabled, removes the two unit files,
  containers, and the Caddy snippet; it preserves data, secrets,
  configuration, the Langfuse versioned image cache, and dependency data.
- Common failures: `dependency_component_missing`,
  `dependency_service_inactive`, `port_conflict`, `wait_timeout`,
  `postgresql_initialization_failed`, `clickhouse_initialization_failed`,
  `minio_initialization_failed`, `http_endpoint_failed`, `acme_not_ready`,
  `trace_not_found`. Rerun the module after fixing the dependency; the
  post-check state file supports resuming the lookup.

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| 2026-11-05 | Split dependencies into independent components; pinned Langfuse 4.72.0 with `/langfuse` subpath | Python regression suite |
| 2026-11-05 | Single-node x86_64 HTTP deployment, initialization, and OTLP post-check | All six component units active; `/langfuse/api/public/health` returned 200; root/child observation lookup passed; identical redeploy reported `changed=0` |
