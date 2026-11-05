# Single-Node CPU Runtime Design

## Status

Approved for implementation planning on 2026-11-05.

## Goal

Provide a self-contained, offline-deployable Langfuse observation runtime on
one Linux CPU node. The runtime supports Langfuse's HTTP entrypoint by
default, with optional HTTPS when a configured domain can complete ACME
validation.

This phase deploys no model inference service and no Agent application.

## Scope

The runtime contains:

- Langfuse Web and Worker.
- PostgreSQL for Langfuse relational data.
- Redis for the Langfuse queue.
- ClickHouse for observation storage and queries.
- MinIO for Langfuse's S3-compatible event storage.
- Caddy as the Langfuse HTTP/HTTPS entrypoint.

The runtime must be deployed to exactly one node. Deployment-specific host
addresses and domains are supplied by the operator and must not be embedded in
release documentation or component defaults.

## Non-Goals

- GPU, CUDA, NVIDIA, local model runtimes, and model inference services.
- A deployed Agent application or SDK integration beyond the post-check trace.
- High availability, clustering, backup automation, alerting, or restore
  automation.
- An implicit deployment to the test node. Live deployment requires a separate
  explicit confirmation after offline artifacts are ready.
- A blanket conversion of binary components to containers.

## Deployment Model

Use one `modules/langfuse/` Ansible component. It owns the complete
single-node runtime so users do not have to enable and order internal
dependencies manually. Internally, every service has an independent systemd
unit and a clear failure boundary.

| Service | Delivery form | systemd unit |
| --- | --- | --- |
| PostgreSQL | Official offline Docker image | `langfuse-postgresql.service` |
| Redis | Offline native binary | `langfuse-redis.service` |
| ClickHouse | Offline static native binary | `langfuse-clickhouse.service` |
| MinIO | Official offline Docker image | `langfuse-minio.service` |
| Langfuse Web | Official offline Docker image | `langfuse-web.service` |
| Langfuse Worker | Official offline Docker image | `langfuse-worker.service` |
| Caddy | Official offline Docker image | `langfuse-caddy.service` |

Container units execute foreground `docker run` commands under systemd. Native
units execute their installed binaries directly. Do not introduce Docker
Compose: it would couple lifecycle management of independent stateful
components and would conflict with the repository's mixed delivery model.

Services start in this order:

1. PostgreSQL, Redis, ClickHouse, and MinIO.
2. Database, queue, and object-storage initialization.
3. Langfuse Web and Worker after all four dependencies are healthy.
4. Caddy after Langfuse Web is ready.

Restart dependencies must mirror this order. Configuration changes restart
only the affected service and its direct consumers when necessary. Deployment
must be idempotent and must not erase data directories.

## Network and TLS

All runtime service listeners bind to `0.0.0.0` as requested. Deployment does
not change host firewall policy; the operator controls LAN and public-network
exposure outside this module.

Caddy is the supported Langfuse browser/API endpoint:

- `tls_enabled: false` is the default. Caddy serves
  `http://<langfuse.domain>` on the configured HTTP port.
- `tls_enabled: true` makes Caddy listen on the configured HTTP and HTTPS
  ports and use ACME for certificate issuance and renewal.
- A TLS-enabled deployment fails clearly if DNS or ACME validation cannot
  succeed. It must not silently fall back to HTTP.

Langfuse Web retains a configurable direct service port for diagnostics and
non-browser API clients. PostgreSQL, Redis, ClickHouse, and MinIO ports are
also configurable and remain directly reachable when the host network permits
it.

## Configuration

`conf.yaml` gains a `langfuse` mapping that controls node selection, endpoint
behavior, and ports:

```yaml
langfuse:
  domain: infra.vpc.com
  tls_enabled: false
  http_port: 80
  https_port: 443
  web_port: 3000
  postgres_port: 5432
  redis_port: 6380
  clickhouse_http_port: 8123
  clickhouse_native_port: 19000
  minio_api_port: 9000
  minio_console_port: 9001
```

`config/configure.py` must create or update a `langfuse` inventory host file
from this configuration and reject zero or more than one runtime node. It must
write non-secret runtime settings to Ansible inventory variables.

The module creates `{{ base_deploy_dir }}/langfuse/secrets.env` only on first
deployment. It contains service passwords, Langfuse encryption material,
initial administrator credentials, and initial API keys. It is generated on
the target with restrictive permissions, reused on later runs, and never
printed, copied into the repository, or documented with real values.

## Offline Artifacts

The download phase retrieves every runtime artifact from the configured
`download_url` into `download_dir`, using a fixed version, architecture-aware
filename, and SHA-256 recorded in the module variables and knowledge card.
Installation never pulls from the public internet.

| Artifact | Form |
| --- | --- |
| `postgresql-image-<arch>-<version>.tar.gz` | `docker save | gzip` archive |
| `minio-image-<arch>-<version>.tar.gz` | `docker save | gzip` archive |
| `langfuse-images-<arch>-<version>.tar.gz` | `docker save | gzip` archive containing Web and Worker |
| `caddy-image-<arch>-<version>.tar.gz` | `docker save | gzip` archive |
| `redis-server-<arch>-<version>.tar.gz` | Native binary archive |
| `clickhouse-x86_64-<version>.tar.gz` | Native static-binary archive |

Docker artifacts are loaded with `docker load`; native artifacts are extracted
into versioned deployment directories with stable home symlinks. ClickHouse is
explicitly `x86_64` only in this phase and the pre-check must reject other
architectures. Build and checksum validation instructions belong in the
component knowledge card and the offline packaging guide.

## Directories and Initialization

Program configuration resides under `{{ base_deploy_dir }}/langfuse/`. Stateful
data resides below `{{ data_dirs[0] }}/langfuse/`, with per-service
subdirectories for PostgreSQL, Redis, ClickHouse, and MinIO. Logs use the
existing `base_log_dir` convention.

After data services are healthy, deployment initializes exactly once:

- PostgreSQL database and Langfuse role.
- ClickHouse database, user, and required query-log configuration.
- Redis with `appendonly yes`, `noeviction`, and password authentication.
- MinIO bucket and service credentials for Langfuse event storage.

Langfuse receives connection strings and S3 settings from the generated
secrets and runtime configuration. Its Web and Worker images use the selected
fixed upstream version. Caddy uses the configured domain and TLS mode.

## Validation

Implementation must provide:

1. Python regression tests for configuration mapping, one-node enforcement,
   module ordering, artifact declarations, and release-package boundaries.
2. Static Ansible syntax checks and rendered-template assertions for systemd,
   Caddy, Redis, ClickHouse, and container start scripts.
3. Module post-checks that verify every systemd unit is active and each
   dependency is reachable.
4. An end-to-end Langfuse check that posts an OTLP trace containing a root
   span and child span, then retrieves both through the Langfuse Public API.
5. HTTP endpoint validation in every environment and HTTPS validation when
   `tls_enabled` is enabled.
6. `python3 -m pytest tests -v` and `bash tools/verify_release.sh` before
   each implementation commit that changes deployment or release behavior.

The live acceptance run on `single-x86` is a separate final step after
artifacts exist and requires explicit approval to modify that host.

## Documentation

Implementation must add `docs/components/langfuse/langfuse.md` based on
`docs/_template/component.md`. It must document artifact names and checksums,
service ownership, deployment order, configuration, health checks, upgrade
limits, rollback behavior, and non-destructive uninstall behavior without
recording environment addresses or secret values.

The README and test-environment guide must describe the new CPU-only
observation runtime accurately. The offline packaging guide must cover
image-archive and native-binary artifact handling for this component.
