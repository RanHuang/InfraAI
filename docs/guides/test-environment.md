# Test Environment Guide

## Scope

Use a disposable single-node test environment for validating the current
deployment workflow. GPU and local model runtime modules have been removed
from the repository. The next separate phase will design the CPU AI Agent
runtime; this guide does not claim that runtime is available yet.

## Prerequisites

- One reachable Linux deployment node with a supported package manager.
- A local controller with Python 3, Ansible, GNU tar, and the repository
  checkout.
- Sufficient writable space at the selected data-disk mount path for
  downloads, images, and installed infrastructure components.
- Network access to approved artifact sources, or a complete validated
  offline artifact set.
- The ability to use the deployment account's approved privilege-escalation
  arrangement.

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
  installation.
- Run the component post-checks and service checks exposed by the deployed
  modules.
- Run `bash tools/verify_release.sh` for any deployment, packaging, or release
  tooling modification.
