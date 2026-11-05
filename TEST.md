# Manual Deployment Test

Use a disposable single-node environment. This guide intentionally uses
placeholders and does not include environment-specific addresses or
authentication material. It validates infrastructure and the single-node CPU
observation runtime only; no Agent application or model inference is deployed.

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

## 7. Single-Node Observation Runtime

The runtime is composed of independent components. Deploy them in this order:

```text
base -> docker -> postgresql -> redis -> clickhouse -> minio -> caddy -> langfuse
```

1. Set one runtime node in `conf.yaml`, at least one directory in `dirs`, and a
   hostname in `langfuse.domain` (no scheme or port). Keep
   `tls_enabled: false` for the initial HTTP-only validation.
2. Configure inventory and download every artifact:

```bash
PYTHONPATH=. python3 config/configure.py -c base
PYTHONPATH=. python3 config/configure.py -c docker
for component in postgresql redis clickhouse minio caddy langfuse; do
  PYTHONPATH=. python3 config/configure.py -c "$component"
done
python3 ansible/gen.py inventory
for component in postgresql redis clickhouse minio caddy langfuse; do
  ansible-playbook -i ansible/inventory.yaml "modules/$component/download.yaml"
done
```

3. Deploy components without the download tag, verifying each stage:

```bash
for component in postgresql redis clickhouse minio caddy langfuse; do
  ansible-playbook -i ansible/inventory.yaml "modules/$component/deploy.yaml" --skip-tags download
done
```

Expected results:

- PostgreSQL, Redis, ClickHouse, and MinIO units are active and pass their
  authenticated protocol checks.
- Langfuse Web/Worker units are active.
- `http://<langfuse.domain>:<http_port>/langfuse/api/public/health` returns 200.
- The Langfuse post-check retrieves both the root span and the child span
  through `/langfuse/api/public/v2/observations?traceId=...`.
- Caddy validates and serves the `/langfuse` site snippet.

4. Re-run deployment with unchanged configuration. Secrets, data, and running
   services must remain unchanged; only tasks with changed inputs may restart
   their direct consumers.

5. Optional TLS validation requires a public domain whose ACME verification
   traffic reaches the target. Set `langfuse.tls_enabled: true`, re-run
   `config/configure.py -c langfuse` (which updates
   `caddy_tls_enabled`), then re-run `langfuse` and `caddy`. A failed TLS check
   must fail the playbook and must not fall back to HTTP. Without those
   conditions, record HTTPS as configuration-validated only.

Do not delete data directories, secrets, or ACME state during a test. Use a
disposable copy for destructive uninstall validation.
