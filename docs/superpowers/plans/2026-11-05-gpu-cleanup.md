# GPU Dependency Cleanup Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remove GPU, CUDA, NVIDIA, and local model runtime dependencies from the repository while retaining CPU-neutral infrastructure modules.

**Architecture:** Treat cleanup as a repository-only contract. Delete GPU and local-model modules, remove their inventory and module-list references, and reduce Qdrant to its existing CPU package. Lock the new repository boundary with local Python tests and the existing release archive verifier; do not connect to or uninstall anything from deployment hosts.

**Tech Stack:** Bash, Ansible YAML, Python 3 standard-library `unittest`, pytest, GNU tar, Markdown.

---

## File Structure

| File | Responsibility |
| --- | --- |
| `modules/` | Delete GPU, CUDA, Conda, and local model component directories; retain only CPU-neutral infrastructure modules. |
| `modules.list` | Reference only retained infrastructure modules. |
| `ansible/inventory/children.yaml` | Remove the unused `gpu` inventory group. |
| `ansible/inventory/vars.yaml` | Remove the local-model-only download directory. |
| `modules/qdrant/vars.yaml` | Use the CPU Qdrant archive directly with no GPU selection variables. |
| `modules/qdrant/template/config.yaml` | Remove the GPU indexing configuration block. |
| `README.md` | Describe the completed cleanup and retained infrastructure surface. |
| `AGENTS.md` | Treat CPU runtime migration as a future phase rather than an in-progress GPU cleanup. |
| `docs/guides/test-environment.md` | Describe the post-cleanup repository and CPU runtime migration boundary. |
| `docs/guides/offline-packaging.md` | Remove the local-model download-directory example. |
| `tests/test_release_package.py` | Regression coverage for deleted modules, CPU-only Qdrant configuration, documentation, and archive contents. |

### Task 1: Add failing GPU cleanup boundary tests

**Files:**
- Modify: `tests/test_release_package.py`

- [ ] **Step 1: Add a failing repository-boundary test**

Add this method inside `ReleasePackageTests`:

```python
    def test_gpu_and_local_model_dependencies_are_removed(self):
        deleted_modules = (
            "nvidia_container",
            "nvidia_cuda",
            "python_conda",
            "vllm",
            "llm-single",
            "embedding",
            "reranker",
            "ollama",
        )

        for module in deleted_modules:
            self.assertFalse((ROOT / "modules" / module).exists(), module)

        modules_list = (ROOT / "modules.list").read_text(encoding="utf-8")
        inventory = (
            ROOT / "ansible" / "inventory" / "children.yaml"
        ).read_text(encoding="utf-8")
        inventory_vars = (
            ROOT / "ansible" / "inventory" / "vars.yaml"
        ).read_text(encoding="utf-8")
        qdrant_vars = (ROOT / "modules" / "qdrant" / "vars.yaml").read_text(
            encoding="utf-8"
        )
        qdrant_config = (
            ROOT / "modules" / "qdrant" / "template" / "config.yaml"
        ).read_text(encoding="utf-8")

        for forbidden in (
            "nvidia_container",
            "nvidia_cuda",
            "python_conda",
            "vllm",
            "llm-single",
            "embedding",
            "reranker",
            "ollama",
        ):
            self.assertNotIn(forbidden, modules_list)
        self.assertNotIn("gpu:", inventory)
        self.assertIn(
            "qdrant_pkg: qdrant-x86_64-unknown-linux-musl-v{{qdrant_version}}.tar.gz",
            qdrant_vars,
        )
        self.assertNotIn("gpu_enabled", qdrant_vars)
        self.assertNotIn("qdrant_pkg_gpu", qdrant_vars)
        self.assertNotIn("qdrant_pkg_cpu", qdrant_vars)
        self.assertNotIn("llm_download_dir", inventory_vars)
        self.assertNotIn("gpu:", qdrant_config)
        self.assertNotIn("gpu_enabled", qdrant_config)
        self.assertNotIn("nvidia", qdrant_config.lower())
```

- [ ] **Step 2: Extend the existing archive test with deleted-module assertions**

In `test_package_archive_excludes_development_assets_and_python_caches`, after
reading `entries`, add:

```python
            for module in (
                "nvidia_container",
                "nvidia_cuda",
                "python_conda",
                "vllm",
                "llm-single",
                "embedding",
                "reranker",
                "ollama",
            ):
                self.assertFalse(
                    any(
                        entry.startswith(f"{project_name}/modules/{module}/")
                        for entry in entries
                    ),
                    f"archive contains deleted module: {module}",
                )
```

- [ ] **Step 3: Run the new tests and confirm red**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_gpu_and_local_model_dependencies_are_removed -v
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_package_archive_excludes_development_assets_and_python_caches -v
```

Expected: both fail because GPU/local-model directories, GPU inventory, and
GPU-oriented Qdrant variables still exist.

- [ ] **Step 4: Commit the failing contract**

```bash
git add tests/test_release_package.py
git commit -m "test: define GPU cleanup boundary"
```

Expected: one commit containing only the regression contract.

### Task 2: Remove GPU and local-model modules and simplify Qdrant

**Files:**
- Delete: `modules/nvidia_container/`
- Delete: `modules/nvidia_cuda/`
- Delete: `modules/python_conda/`
- Delete: `modules/vllm/`
- Delete: `modules/llm-single/`
- Delete: `modules/embedding/`
- Delete: `modules/reranker/`
- Delete: `modules/ollama/`
- Modify: `modules.list`
- Modify: `ansible/inventory/children.yaml`
- Modify: `ansible/inventory/vars.yaml`
- Modify: `modules/qdrant/vars.yaml`
- Modify: `modules/qdrant/template/config.yaml`

- [ ] **Step 1: Delete each removed component directory**

Run:

```bash
rm -rf modules/nvidia_container modules/nvidia_cuda modules/python_conda \
  modules/vllm modules/llm-single modules/embedding modules/reranker \
  modules/ollama
```

Do not delete `modules/base`, `modules/docker`, `modules/registry`,
`modules/python_base`, or `modules/qdrant`.

- [ ] **Step 2: Replace `modules.list` with retained component references**

Replace its content with:

```text
# 部署组件清单，'#'注释
base
docker
registry
#python_base
#qdrant
```

This keeps the existing active infrastructure sequence while retaining
CPU-neutral optional modules without enabling a new runtime component.

- [ ] **Step 3: Remove the GPU inventory group**

Replace `ansible/inventory/children.yaml` with:

```yaml
base:
  nodes:
python:
  nodes:
```

Do not add a new inventory group in this cleanup phase.

- [ ] **Step 4: Remove the unused local-model download directory**

Delete this line from `ansible/inventory/vars.yaml`:

```yaml
  llm_download_dir: '{{download_dir}}/llm'
```

All removed local model modules were the only consumers of this value.

- [ ] **Step 5: Replace the Qdrant package-selection variables**

At the beginning of `modules/qdrant/vars.yaml`, replace the current conditional
package block with:

```yaml
qdrant_version: 1.16.2
qdrant_pkg: qdrant-x86_64-unknown-linux-musl-v{{qdrant_version}}.tar.gz
```

Leave the remaining Qdrant paths and port values unchanged.

- [ ] **Step 6: Remove Qdrant GPU indexing configuration**

Delete the entire top-level `gpu:` block at the end of
`modules/qdrant/template/config.yaml`, including its `gpu_enabled` Jinja
condition and all GPU device settings. Leave the preceding `tls.cert_ttl`
setting as the final template setting.

- [ ] **Step 7: Run the cleanup-boundary tests and confirm green**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_gpu_and_local_model_dependencies_are_removed -v
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_package_archive_excludes_development_assets_and_python_caches -v
```

Expected: both tests pass.

- [ ] **Step 8: Commit the repository cleanup**

```bash
git add modules.list ansible/inventory/children.yaml modules/qdrant/vars.yaml
git add -u modules
git commit -m "refactor: remove GPU and local model modules"
```

Expected: one commit that removes only the eight component trees and updates
the related configuration.

### Task 3: Update active documentation and its regression contract

**Files:**
- Modify: `tests/test_release_package.py`
- Modify: `README.md`
- Modify: `AGENTS.md`
- Modify: `docs/guides/test-environment.md`
- Modify: `docs/guides/offline-packaging.md`

- [ ] **Step 1: Add a failing active-documentation test**

Add this method inside `ReleasePackageTests`:

```python
    def test_active_documentation_states_gpu_cleanup_is_complete(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        environment = (
            ROOT / "docs" / "guides" / "test-environment.md"
        ).read_text(encoding="utf-8")
        offline = (
            ROOT / "docs" / "guides" / "offline-packaging.md"
        ).read_text(encoding="utf-8")

        for document in (readme, agents, environment):
            self.assertIn("CPU", document)
        self.assertIn("后续阶段", readme)
        self.assertIn("next separate phase", environment)
        self.assertIn("separate phase", agents)

        for forbidden in (
            "| CUDA |",
            "Nvidia Container Toolkit",
            "| Miniconda3 |",
            "| VLLM |",
            "| LLM |",
            "| ollama |",
        ):
            self.assertNotIn(forbidden, readme)
        self.assertNotIn("GPU-related modules remain", environment)
        self.assertNotIn("llm_download_dir", offline)
```

- [ ] **Step 2: Update the existing README direction test**

In `test_readme_states_cpu_agent_infrastructure_direction`, replace the
current expected strings with:

```python
        for expected in (
            "单节点 CPU",
            "AI Agent",
            "GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除",
            "后续阶段",
        ):
            self.assertIn(expected, readme)
```

- [ ] **Step 3: Run the documentation tests and confirm red**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_active_documentation_states_gpu_cleanup_is_complete -v
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_readme_states_cpu_agent_infrastructure_direction -v
```

Expected: both fail because active documents still describe GPU components as
present and the existing README test still expects NVIDIA modules to be
enabled.

- [ ] **Step 4: Update README positioning and component inventory**

Replace the second overview paragraph with:

```markdown
GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除。本阶段仅保留通用基础设施组件；Langfuse 及其依赖的单节点 CPU 运行时迁移将在后续阶段独立设计和实施。
```

Delete the two `### 补充说明` entries for `python_conda` and the
`python_base`/`python_conda` conflict. Delete these rows from the component
table: CUDA, Nvidia Container Toolkit, Miniconda3, VLLM, LLM, and ollama.
Keep the Ansible, Python, Registry, Docker, and Qdrant rows unchanged.

- [ ] **Step 5: Update governance and environment documentation**

In `AGENTS.md`, replace the two-line introduction with:

```markdown
InfraAI has removed GPU and local model runtime dependencies. The next
separate phase designs and implements single-node CPU AI Agent runtime
components.
```

Replace the GPU-removal restriction with:

```markdown
- Do not add GPU, CUDA, NVIDIA, or local model runtime dependencies outside an
  explicitly approved architecture change.
```

In `docs/guides/test-environment.md`, replace the second Scope paragraph with:

```markdown
GPU and local model runtime modules have been removed from the repository.
The next separate phase will design the CPU AI Agent runtime; this guide does
not claim that runtime is available yet.
```

In `docs/guides/offline-packaging.md`, change:

```markdown
- Preserve the directory layout expected by `download_dir` and
  module-specific locations such as `llm_download_dir`.
```

to:

```markdown
- Preserve the directory layout expected by `download_dir` and each retained
  module's documented artifact variables.
```

- [ ] **Step 6: Run the documentation tests and confirm green**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_active_documentation_states_gpu_cleanup_is_complete -v
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_readme_states_cpu_agent_infrastructure_direction -v
```

Expected: both tests pass.

- [ ] **Step 7: Commit the documentation alignment**

```bash
git add README.md AGENTS.md docs/guides/test-environment.md \
  docs/guides/offline-packaging.md tests/test_release_package.py
git commit -m "docs: record completed GPU cleanup"
```

Expected: one commit containing only active documentation and its regression
test.

### Task 4: Run the complete local release gate

**Files:**
- Verify: `tests/test_release_package.py`
- Verify: `tools/verify_release.sh`

- [ ] **Step 1: Run all automated tests**

Run:

```bash
python3 -m pytest tests -v
```

Expected: all tests pass without network, remote SSH, Ansible execution, or
artifact downloads.

- [ ] **Step 2: Build and inspect the release archive**

Run:

```bash
bash tools/verify_release.sh
project_name=$(basename "$PWD")
package="${project_name}-latest.tar.gz"
if tar tzf "$package" | rg -q \
  "^${project_name}/modules/(nvidia_container|nvidia_cuda|python_conda|vllm|llm-single|embedding|reranker|ollama)/"; then
  echo "forbidden module found in $package" >&2
  exit 1
fi
```

Expected: the verifier reports success and the `if` body is not executed.

- [ ] **Step 3: Check scope and whitespace**

Run:

```bash
git diff --check main...HEAD
git diff --name-only main...HEAD | rg \
  '^(install\.sh|download\.sh|configure\.sh|prepare\.sh|conf\.yaml)$'
protected_status=$?
test "$protected_status" -eq 1
```

Expected: no whitespace errors; no protected deployment-flow file is changed.

- [ ] **Step 4: Remove generated local artifacts and confirm status**

Run:

```bash
rm -f "$(basename "$PWD")-latest.tar.gz"
rm -rf tests/__pycache__
git status --short
```

Expected: no generated archive or Python cache is staged or committed. Retain
only intentional implementation changes until they are committed.

## Final Verification

- [ ] The eight deleted directories do not exist.
- [ ] `modules.list`, inventory, Qdrant variables, active documentation, and
  release archives contain no GPU or removed-local-model references.
- [ ] `base`, `docker`, `registry`, `python_base`, and `qdrant` remain.
- [ ] `python3 -m pytest tests -v` passes.
- [ ] `bash tools/verify_release.sh` passes.
- [ ] No deployment host was contacted or modified.
