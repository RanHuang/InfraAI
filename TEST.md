# Manual Deployment Test

Use a disposable single-node environment. This guide intentionally uses
placeholders and does not include environment-specific addresses or
authentication material.

## 1. Prepare the Release Archive

From the repository root:

```bash
bash tools/verify_release.sh
```

Copy the generated `InfraAI-latest.tar.gz` to the test controller, then
extract it:

```bash
tar xzf InfraAI-latest.tar.gz
cd InfraAI
```

## 2. Configure the Test Target

Edit `conf.yaml` so it uses only these placeholder values:

```yaml
nodes:
  - <deployment-node-ip>
dirs:
  - <data-disk-mount-path>
```

Review `modules.list` without changing its enabled component order.

## 3. Prepare Ansible

```bash
bash configure.sh
```

This generates the inventory and configures Ansible. Confirm that the generated
inventory represents the intended single test node before continuing.

## 4. Download Offline Artifacts

```bash
bash download.sh
```

Confirm the configured download directory contains the artifacts required by
the enabled modules.

## 5. Install Enabled Modules

```bash
bash install.sh
```

Review the module post-check output and any installed service status. Capture
only non-sensitive logs in the test record.

## 6. Release-Boundary Regression

From the repository root, run:

```bash
python3 -m pytest tests -v
bash tools/verify_release.sh
```

Do not retain generated archives, Python caches, or test caches in a commit.
