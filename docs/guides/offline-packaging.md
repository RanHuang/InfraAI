# Offline Packaging Guide

## Scope

Offline artifacts are the files placed in the configured Ansible
`download_dir` for module installation. Keep the artifact inventory specific
to the enabled modules and their `download.yaml` or deployment playbooks.

## Artifact Rules

- Record the exact filename, version, architecture, source, and integrity
  check in the component knowledge card.
- Use stable, descriptive filenames so the module variables can reference
  them without ambiguity.
- Validate checksums or signatures before transferring artifacts into an
  offline environment.
- Preserve the directory layout expected by `download_dir` and
  module-specific locations such as `llm_download_dir`.
- Do not place environment addresses, authentication material, or private
  repository details in documentation or release archives.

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
