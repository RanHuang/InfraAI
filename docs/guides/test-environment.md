# Test Environment Guide

## Scope

Use a disposable single-node test environment for validating the current
deployment workflow. The long-term target is CPU AI Agent infrastructure, but
current GPU-related modules remain in the repository until separate migration
work changes them.

## Prerequisites

- One reachable Linux deployment node with a supported package manager.
- A local controller with Python 3, Ansible, GNU tar, and the repository
  checkout.
- Sufficient writable space at the selected data-disk mount path for
  downloads, images, models, and installed components.
- Network access to approved artifact sources, or a complete validated
  offline artifact set.
- The ability to use the deployment account's approved privilege-escalation
  arrangement.

Do not put real node addresses, user identities, authentication material, or
environment-specific paths in this guide or its test records.

## Configuration

Set the deployment node and data-disk mount path only in the local
`conf.yaml`. Run `python3 config/configure.py` to generate the inventory
inputs, then run `bash ansible/config_ansible_cfg.sh` before invoking download
or install scripts.

## Validation Boundaries

- Start with the enabled modules in `modules.list`; do not enable or reorder
  components for a documentation-only change.
- Confirm artifacts are present in the configured download directories before
  installation.
- Run the component post-checks and service checks exposed by the deployed
  modules.
- Run `bash tools/verify_release.sh` for any deployment, packaging, or release
  tooling modification.
