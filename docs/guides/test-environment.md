# Test Environment Guide

## Scope

Use a disposable single-node test environment for validating the current
deployment workflow. GPU and local model runtime modules have been removed from
the repository. The repository now provides independent CPU infrastructure
components (PostgreSQL, Redis, ClickHouse, MinIO, Caddy) and a Langfuse
application component that composes them. No Agent application or model
inference service is part of this phase.

## Prerequisites

- One reachable Linux `x86_64` deployment node with a supported package
  manager. The Langfuse runtime is x86_64 only in this phase.
- A local controller with Python 3, Ansible, GNU tar, and the repository
  checkout.
- Sufficient writable space at the selected data-disk mount path for
  downloads, images, and installed infrastructure components. The Langfuse
  pre-check requires at least 8 GiB memory and 20 GiB free space.
- Network access to approved artifact sources, or a complete validated
  offline artifact set. For HTTP-only Langfuse deployment, the target does not
  need public internet access; HTTPS with ACME does.
- The ability to use the deployment account's approved privilege-escalation
  arrangement.
- A Docker daemon and system Python 3 on the target; the module pre-check
  verifies both.

Do not put real node addresses, user identities, authentication material, or
environment-specific paths in this guide or its test records.

## Configuration

Set the deployment node and data-disk mount path only in the local
`conf.yaml`. Run `bash configure.sh` to generate the inventory and configure
Ansible before invoking download or install scripts.

## Validation Boundaries

- Start with the enabled modules in `modules.list`; do not enable or reorder
  components for a documentation-only change.
- Confirm artifacts are present in the configured download directories before
  installation, and confirm their SHA-256 values match
  `modules/langfuse/vars.yaml`.
- Run the component post-checks and service checks exposed by the deployed
  modules.
- Validate Langfuse over HTTP in every environment. Validate HTTPS only when a
  public domain and ACME verification path are actually available; do not mark
  a statically rendered configuration as live HTTPS success.
- Run `bash tools/verify_release.sh` for any deployment, packaging, or release
  tooling modification.
