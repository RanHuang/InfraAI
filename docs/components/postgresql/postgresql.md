# Component Knowledge Card: `postgresql`

## Purpose

Provides a reusable single-node PostgreSQL service for Langfuse and future
applications. It owns only the server, its administrator credentials, and the
data directory; consumers create their own databases and roles.

## Ownership and Scope

- Module directory: `modules/postgresql/`
- Supported OS/architecture: Linux `x86_64`
- Dependencies: `base` and `docker`; one or more `postgresql` nodes

## Version and Sources

- Version: PostgreSQL 16.15
- Artifact: `postgresql-image-x86_64-16.15.tar.gz`
- SHA-256: `4fbab032ee7c80fb2434c738f7162d378442affe1accc097039ae98bd431ba69`
- Source: official `postgres:16.15` image
- Integrity: `download.yaml` checksum plus target-side SHA-256 check

## Offline Artifacts

The `docker save | gzip` archive is placed in `download_dir` and loaded with
`docker load --input`. No internet access is used during installation.

## Deployment Flow

1. `download.yaml` fetches the archive.
2. `pre_check.yaml` validates Linux/x86_64, the archive checksum, Docker,
   Python, systemd, the port, and the existing `PG_VERSION` major.
3. `install.yaml` creates `{{ base_deploy_dir }}/postgresql` and
   `{{ data_dirs[0] }}/postgresql`, generates `secrets.env`, renders
   `postgresql.env`, loads the image, writes `start.sh` and
   `postgresql.service`, writes `connection.env`, and starts the service.
4. `post_check.yaml` verifies the unit, `pg_isready`, and `SELECT 1`.

`connection.env` (mode `0600`) exposes `POSTGRES_HOST`, `POSTGRES_PORT`,
`POSTGRES_ADMIN_USER`, `POSTGRES_ADMIN_PASSWORD`, and
`POSTGRES_ADMIN_DATABASE` to other components.

The data directory is created only on first deployment with the image's
`postgres` uid/gid and is never re-owned on later runs. Re-applying root
ownership while PostgreSQL is running makes the server unable to read its data
files.

## Validation and Operations

- Pre-check: artifact, Docker, prerequisites, port ownership, and major
  version compatibility.
- Post-check: active unit, accepting connections, and an administrative query.
- Upgrade: only the same major version is supported; a major-version change is
  rejected until a backup/migration procedure is added.
- Uninstall: disabled by default; removes the unit/container only and keeps
  data, secrets, and configuration.
- Common failures: `port_conflict`, `target_artifact_checksum_mismatch`,
  `unsupported_postgresql_data_version`.

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| 2026-11-05 | Split from the bundled Langfuse module | Python regression suite |
| 2026-11-05 | Fixed data-directory ownership on re-entry | Single-node x86_64 redeploy passed with `changed=0` |
