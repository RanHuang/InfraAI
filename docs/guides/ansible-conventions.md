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
2. Run `python3 config/configure.py` to prepare inventory values for supported
   base, Docker, and registry configuration.
3. Run `bash ansible/config_ansible_cfg.sh` to generate the local Ansible
   configuration.
4. Run `bash download.sh` to execute `download.yaml` for each enabled module
   that supplies one.
5. Run `bash install.sh` to iterate `modules.list` and run each enabled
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
