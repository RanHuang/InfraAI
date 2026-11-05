# Component Knowledge Card: `redis`

## Purpose

Provides a reusable single-node Redis service for queues and caches. Langfuse
uses it as its BullMQ backend, but the component has no Langfuse-specific
configuration.

## Ownership and Scope

- Module directory: `modules/redis/`
- Supported OS/architecture: Linux `x86_64`
- Dependencies: `base`; one or more `redis` nodes

## Version and Sources

- Version: Redis 8.10.2
- Artifact: `redis-server-x86_64-8.10.2.tar.gz`
- SHA-256: `5abd7af12a678ba8820991978cb0d08cacd99173e2df27425cbb8ed14f704123`
- Source: Redis 8.10.2 source built for x86_64
- Integrity: download checksum plus target-side SHA-256 check

## Offline Artifacts

The native archive is placed in `download_dir` and extracted into
`{{ base_deploy_dir }}/redis-8.10.2`; a stable `redis` symlink points at it.

## Deployment Flow

1. `download.yaml` fetches the archive.
2. `pre_check.yaml` validates the archive, platform, and port.
3. `install.yaml` extracts the binaries, creates `secrets.env`, renders
   `redis.conf` with the secret injected on the target, writes
   `connection.env` and `redis.service`, and starts Redis.
4. `post_check.yaml` verifies authenticated `PING`, `appendonly yes`, and
   `maxmemory-policy noeviction`.

`connection.env` exposes `REDIS_HOST`, `REDIS_PORT`, and `REDIS_PASSWORD`.

## Validation and Operations

- Pre-check: artifact checksum, x86_64, port ownership.
- Post-check: unit active, authenticated PING, persistence, eviction policy.
- Upgrade: install the new versioned directory and switch the symlink; verify
  data compatibility before removing the old directory.
- Uninstall: disabled by default; preserves data, secrets, binaries, and logs.
- Common failures: `port_conflict`, `target_artifact_checksum_mismatch`,
  authentication failures during post-check.

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| 2026-11-05 | Split from the bundled Langfuse module | Python regression suite; single-node x86_64 deployment and redeploy passed with `changed=0` |
