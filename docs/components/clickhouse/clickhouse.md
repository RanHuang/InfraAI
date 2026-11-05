# Component Knowledge Card: `clickhouse`

## Purpose

Provides a reusable single-node ClickHouse service for analytical workloads.
Langfuse creates its own database and user through the administrative user.

## Ownership and Scope

- Module directory: `modules/clickhouse/`
- Supported OS/architecture: Linux `x86_64` only
- Dependencies: `base`; one or more `clickhouse` nodes

## Version and Sources

- Version: 26.4.5.143
- Artifact: `clickhouse-x86_64-26.4.5.143.tar.gz`
- SHA-256: `09a0a013adbe3e3f6e402b8404cbbeb3815f907623cc0f1ec95c81fe6a1077c2`
- Source: official `clickhouse-common-static-26.4.5.143-amd64.tgz`
- Integrity: download checksum plus target-side SHA-256 check

## Offline Artifacts

The archive contains the single `clickhouse` binary and is extracted into
`{{ base_deploy_dir }}/clickhouse-26.4.5.143` with a stable `clickhouse`
symlink.

## Deployment Flow

1. `download.yaml` fetches the archive.
2. `pre_check.yaml` validates x86_64, the archive, and both HTTP/native ports.
3. `install.yaml` creates the `clickhouse` system user, directories, binary,
   `config.xml`, a target-rendered `users.xml` containing the administrator
   password hash, `connection.env`, and `clickhouse.service`.
4. `post_check.yaml` verifies the unit, `/ping`, native `SELECT 1`, and the
   presence of `system.query_log`.

`connection.env` exposes `CLICKHOUSE_HOST`, `CLICKHOUSE_HTTP_PORT`,
`CLICKHOUSE_NATIVE_PORT`, `CLICKHOUSE_ADMIN_USER`,
`CLICKHOUSE_ADMIN_PASSWORD`, and `CLICKHOUSE_BINARY`.

The server configuration declares `user_directories` with the XML users file
and a writable `local_directory` under the data directory. Without the local
directory, SQL `CREATE USER` fails with
`ACCESS_STORAGE_FOR_INSERTION_NOT_FOUND`, which prevents consumers from
creating their own application users.

## Validation and Operations

- Pre-check: artifact, x86_64, ports.
- Post-check: HTTP/native authentication, query_log existence.
- Upgrade: install a new versioned directory and switch the symlink; verify
  data compatibility first.
- Uninstall: disabled by default; preserves data, configuration, secrets, and
  binaries.
- Common failures: `port_conflict`, `target_artifact_checksum_mismatch`,
  `clickhouse_query_failed`.

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| 2026-11-05 | Split from the bundled Langfuse module | Python regression suite |
| 2026-11-05 | Added writable local access storage for SQL-managed users | Single-node x86_64 deployment and consumer initialization passed |
