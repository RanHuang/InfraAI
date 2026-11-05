# Component Knowledge Card: `minio`

## Purpose

Provides a reusable single-node S3-compatible object store using the native
MinIO server and client binaries. Consumers create their own buckets, users,
and policies.

## Ownership and Scope

- Module directory: `modules/minio/`
- Supported OS/architecture: Linux `x86_64`
- Dependencies: `base`; one or more `minio` nodes

## Version and Sources

- Server: `RELEASE.2025-09-07T16-13-09Z`, SHA-256
  `7c5bd8512c6e966455b1d198209358b2d191c77a83ab377c4073281065fb855f`
- Client: `mc.RELEASE.2025-08-13T08-35-41Z`, SHA-256
  `01f866e9c5f9b87c2b09116fa5d7c06695b106242d829a8bb32990c00312e891`
- Source: official MinIO release binaries
- Integrity: download checksums plus target-side SHA-256 checks

## Offline Artifacts

Both bare binaries are placed in `download_dir`; no archive extraction or
container image is used.

## Deployment Flow

1. `download.yaml` fetches both binaries.
2. `pre_check.yaml` validates the binaries, platform, and API/console ports.
3. `install.yaml` creates the `minio` system user, versioned binary directory,
   data directory, `secrets.env`, `minio.env` (readable by the service group),
   `connection.env`, and `minio.service`; then starts the service.
4. `post_check.yaml` verifies the unit, `/minio/health/ready`, and
   authenticated `mc admin info`.

`connection.env` exposes `MINIO_ENDPOINT`, `MINIO_API_PORT`,
`MINIO_CONSOLE_PORT`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`, and
`MINIO_MC_BIN` for consumers.

## Validation and Operations

- Pre-check: binary checksums, x86_64, ports.
- Post-check: health endpoint and authenticated administration.
- Upgrade: install a new versioned directory and switch the `minio` symlink;
  keep the old directory for rollback.
- Uninstall: disabled by default; preserves data, credentials, binaries, and
  configuration.
- Common failures: `port_conflict`, `target_artifact_checksum_mismatch`,
  `minio_verification_failed`.

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| 2026-11-05 | Split from the bundled Langfuse module; switched to native binaries | Python regression suite; single-node x86_64 deployment and redeploy passed with `changed=0` |
