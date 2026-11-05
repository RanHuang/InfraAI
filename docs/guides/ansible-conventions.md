# Ansible Conventions

## Current Layout

InfraAI deployable components live under `modules/<component>/`. A component
commonly provides `deploy.yaml`, `download.yaml`, and `vars.yaml`. It can also
contain `pre_check.yaml`, `post_check.yaml`, `uninstall.yaml`, `install*.yaml`,
`template/`, `files/`, and nested playbooks. Not every component has every
file; follow the shape already used by the module being changed.

`deploy.yaml` is the component entry point. It imports installation,
configuration, pre-check, post-check, and, in some modules, download
playbooks. `download.yaml` is normally a localhost playbook tagged `download`
that stores artifacts in the inventory's `download_dir`.

Shared inventory inputs are under `ansible/inventory/`. `config/configure.py`
reads `conf.yaml`, writes host files, and updates shared Ansible variables.
`ansible/config_ansible_cfg.sh` generates the local Ansible client
configuration from `ansible/ansible.cfg.tpl`.

## Execution Flow

Run the existing scripts from the repository root in this order:

1. Set the target nodes and data directories in `conf.yaml`.
2. Run `bash configure.sh` to prepare inventory values for supported base,
   Docker, and registry configuration, generate the inventory, and configure
   the local Ansible client.
3. Run `bash download.sh` to execute `download.yaml` for each enabled module
   that supplies one.
4. Run `bash install.sh` to iterate `modules.list` and run each enabled
   module's `deploy.yaml` with download-tagged tasks skipped.

`modules.list` controls component order. Treat changes to that file, and to
the iteration or deployment-state behavior in `download.sh` and `install.sh`,
as release-boundary changes requiring explicit authorization.

## Change Rules

- Keep variables in the component's `vars.yaml` unless they are truly shared
  inventory inputs.
- Preserve existing playbook import order unless the deployment dependency
  changes are intentional and documented.
- Keep downloads local to the download phase when the component already has a
  `download.yaml`.
- Update the component knowledge card based on
  `docs/_template/component.md` when module behavior, artifacts, or validation
  changes.
- Run `bash tools/verify_release.sh` after deployment, packaging, or release
  tooling changes.

## Multi-Play Components

A single component can import several target playbooks with explicit ordering.
`modules/langfuse/` is the reference: `deploy.yaml` imports download,
pre-check, install, initialization, application start, and post-check in that
order. Each imported playbook keeps its own `vars_files: [vars.yaml]`, a play
only declares the handlers for the services whose lifecycle it owns, and
`pre_check.yaml` begins with a `localhost` play so an empty target group
cannot silently skip every target task.

Use `import_playbook` for lifecycle ordering. Handlers remain scoped to their
own play; do not depend on handlers from another playbook or on dynamically
included handler files.

## Component Contracts

Infrastructure components own their services and credentials. A component that
consumes another one reads the owner's `connection.env` under
`{{ base_deploy_dir }}/<component>/` instead of redefining its ports or
passwords. `langfuse` consumes `postgresql`, `redis`, `clickhouse`, and
`minio` this way, and publishes its entrypoint via a Caddy `sites.d` snippet.
Caddy loads every snippet through a glob, so it remains independent of any
specific application.
