# Component Knowledge Card: `<component-name>`

## Purpose

State the component's role in InfraAI and the user-facing capability it
provides.

## Ownership and Scope

- Module directory: `modules/<component-name>/`
- Component owner:
- Supported operating systems and CPU architectures:
- Dependencies and ordering constraints:

## Version and Sources

- Component version:
- Artifact names:
- Approved source location:
- Integrity check method:

Do not record environment addresses, authentication material, or other
sensitive configuration in this card.

## Offline Artifacts

List each file required in `download_dir`, including its filename, intended
destination, and validation command. Describe how the module's `download.yaml`
retrieves it when applicable.

## Deployment Flow

1. Describe inputs from `vars.yaml` or shared inventory variables.
2. List the playbooks imported by `deploy.yaml` in execution order.
3. Describe installed services, files, and data directories.
4. State any idempotency markers or uninstall playbooks.

## Validation and Operations

- Pre-check:
- Post-check:
- Service health check:
- Upgrade procedure:
- Rollback or uninstall procedure:
- Common failure symptoms and recovery:

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| | | |
