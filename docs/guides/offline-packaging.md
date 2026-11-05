# Offline Packaging Guide

## Scope

Offline artifacts are the files placed in the configured Ansible
`download_dir` for module installation. Keep the artifact inventory specific
to the enabled modules and their `download.yaml` or deployment playbooks.

## Current Artifact Set

| Component | Artifact | SHA-256 |
| --- | --- | --- |
| PostgreSQL 16.15 | `postgresql-image-x86_64-16.15.tar.gz` | `4fbab032ee7c80fb2434c738f7162d378442affe1accc097039ae98bd431ba69` |
| Redis 8.10.2 | `redis-server-x86_64-8.10.2.tar.gz` | `5abd7af12a678ba8820991978cb0d08cacd99173e2df27425cbb8ed14f704123` |
| ClickHouse 26.4.5.143 | `clickhouse-x86_64-26.4.5.143.tar.gz` | `09a0a013adbe3e3f6e402b8404cbbeb3815f907623cc0f1ec95c81fe6a1077c2` |
| MinIO server | `minio.RELEASE.2025-09-07T16-13-09Z` | `7c5bd8512c6e966455b1d198209358b2d191c77a83ab377c4073281065fb855f` |
| MinIO client | `mc.RELEASE.2025-08-13T08-35-41Z` | `01f866e9c5f9b87c2b09116fa5d7c06695b106242d829a8bb32990c00312e891` |
| Langfuse 4.72.0 | `langfuse-images-x86_64-4.72.0.tar.gz` | `081e5f00f155f12d3763d8056463e07bbef8ea27de7d554316e79b75ea795825` |
| Caddy 2.10.2 | `caddy-image-x86_64-2.10.2.tar.gz` | `fa564cf4a4e84c3198ed6abfb2fbabd099ee53330a161d291029d90da6ea4ddd` |

The Langfuse Web image is the `4.72.0-subpath` build with
`NEXT_PUBLIC_BASE_PATH=/langfuse`; the Worker uses the official `4.72.0` image.

## Artifact Rules

- Record the exact filename, version, architecture, source, and integrity
  check in the component knowledge card.
- Use stable, descriptive filenames so the module variables can reference
  them without ambiguity.
- Validate checksums or signatures before transferring artifacts into an
  offline environment.
- Preserve the directory layout expected by `download_dir` and each retained
  module's documented artifact variables.
- Do not place environment addresses, authentication material, or private
  repository details in documentation or release archives.

## Docker Image Archives

Containerized components use `docker save | gzip` archives named with their
architecture and fixed version, for example
`langfuse-images-x86_64-3.106.0.tar.gz`. Prepare them on an `x86_64` Linux host:

```bash
docker pull --platform linux/amd64 docker.io/langfuse/langfuse:3.106.0
docker save --output images.tar docker.io/langfuse/langfuse:3.106.0
gzip -n images.tar
```

Use a deterministic gzip invocation (`-n`, no original filename or timestamp),
and always pull with an explicit `linux/amd64` platform. Archives must contain a
root-level `images.tar` that the target loads with
`docker image load --input`. Record the image ID and repository digest in the
component knowledge card. Never copy a source-tarball checksum or registry
digest as the archive SHA-256.

## Native Binary Archives

Native components ship the exact executables needed at runtime, for example
`redis-server-x86_64-7.2.6.tar.gz` and
`clickhouse-x86_64-25.3.6.56.tar.gz`. Build or extract them on a compatible
`x86_64` Linux environment, place the executables at the archive root, and
verify them on the oldest supported target distribution:

```bash
file redis-server
ldd redis-server
redis-server --version
clickhouse version
```

Reject archive members with absolute paths, `..` segments, or symlinks that
point outside the archive.

## Preparing and Locking Checksums

`tools/langfuse/package_artifacts.py` pulls the fixed image references,
verifies the `linux/amd64` platform, writes deterministic `docker save`
archives, checks native inputs, and emits an `artifacts.yaml` mapping with the
final SHA-256 of every archive. Run it only in a networked preparation
environment; it never connects to a deployment target or uploads files.

Its `--native-dir` contains two subdirectories: `redis/` with `redis-server`
and `redis-cli`, and `clickhouse/` with the `clickhouse` binary. Optional
`LICENSE` or `COPYING` files in those directories are included in the archive.
The current reused artifacts were prepared in `~/Workspace/Gitee/Infrastructure`
and uploaded to TOS; MinIO uses bare native binaries rather than an image.
Caddy was built on the `aliyun` host with `docker save | gzip -n` and uploaded
to the same TOS prefix.

After generating the archives:

1. Copy the six archives into the configured `download_dir`.
2. Recompute SHA-256 independently on the controller and on the target.
3. Record the values in `modules/langfuse/vars.yaml` and the component
   knowledge card.
4. Set `langfuse_artifacts_locked: true` only after both sides match.

The module pre-check fails closed while artifacts are unlocked, so an
incomplete preparation cannot be mistaken for a deployable release.

## Prepare an Offline Bundle

1. Review enabled entries in `modules.list`.
2. Inspect each enabled module's `download.yaml`, `vars.yaml`, and
   `deploy.yaml` for required files.
3. Obtain the documented artifacts from approved sources and validate their
   integrity.
4. Place them in the configured download directories with the expected names.
5. Record the artifact set and validation result in each affected component
   knowledge card.

## Release Checks

Offline artifacts needed by deployment remain release assets. Development
documentation, tests, and generated caches do not. Before publishing a
repository release archive, run:

```bash
bash tools/verify_release.sh
```

The verifier confirms that the generated archive excludes development-only
assets; it does not validate external artifact availability or integrity.
Generated `secrets.env`, per-service `.env` files, post-check state, and
artifact preparation directories must never be committed or packaged.
