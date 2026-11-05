# AGENTS.md - AI Collaboration Rules

InfraAI has removed GPU and local model runtime dependencies. The next
separate phase designs and implements single-node CPU AI Agent runtime
components.

## Repository Responsibilities

| Path | Responsibility | Release package |
| --- | --- | --- |
| `modules/` | Ansible component playbooks, variables, templates, and component assets | Yes |
| `ansible/` | Inventory generation and Ansible client configuration | Yes |
| `config/` | Reads `conf.yaml` and prepares inventory values | Yes |
| `utils/` | Shared shell helpers and deployment state management | Yes |
| `tools/` | Release and operational validation scripts | Yes |
| `tests/` | Development regression coverage | No |
| `docs/` | Development guides, design records, and component knowledge | No |
| `AGENTS.md` | Coding Agent collaboration rules | No |

## Deployment and Release Boundaries

- Do not change `modules.list`, `install.sh`, or `download.sh` component
  selection, ordering, or state behavior unless the user explicitly authorizes
  it.
- Do not add GPU, CUDA, NVIDIA, or local model runtime dependencies outside an
  explicitly approved architecture change.
- Development assets such as `docs/`, `AGENTS.md`, `tests/`, Python caches,
  and test caches are excluded from release archives.
- A change to deployment behavior, package composition, or release tooling
  must run `bash tools/verify_release.sh` before commit.
- A module change must add or update a component knowledge card based on
  `docs/_template/component.md`, covering its assets, deployment flow, and
  validation.

## Required References

- Release archive verifier: `tools/verify_release.sh`
- Component knowledge-card template: `docs/_template/component.md`
- Ansible layout and execution conventions:
  `docs/guides/ansible-conventions.md`
- Offline artifact guidance: `docs/guides/offline-packaging.md`
- Test-environment prerequisites: `docs/guides/test-environment.md`

## Commit Checklist

Before committing a Task 3-related change:

1. Run `python3 -m pytest tests -v`.
2. Run `bash tools/verify_release.sh` for deployment, packaging, or release
   changes.
3. Confirm the component knowledge card and relevant guides reflect changed
   behavior.
4. Do not stage generated archives, Python caches, or test caches.
