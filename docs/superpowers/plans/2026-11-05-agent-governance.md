# Agent Governance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Coding Agent collaboration rules, development documentation, and release-package quality gates to InfraAI without changing deployment behavior.

**Architecture:** Keep deployment files as the runtime boundary and put all development-only material under `docs/`, `tests/`, and `AGENTS.md`. Extend the existing `package.sh` archive command with explicit exclusions, then use `tools/verify_release.sh` to inspect the archive contents; small Python tests lock both contracts in place.

**Tech Stack:** Bash, GNU tar, Python 3 standard-library `unittest`, pytest test discovery, Markdown, existing Ansible deployment layout.

---

## File Structure

| File | Responsibility |
| --- | --- |
| `package.sh` | Exclude development-only files and caches while preserving the current archive name and flow. |
| `tools/verify_release.sh` | Build or inspect a release archive and fail when excluded development assets are present. |
| `tests/test_release_package.py` | Regression tests for package exclusions, verifier rules, and governance references. |
| `AGENTS.md` | Repository rules for Coding Agent work, release boundaries, and documentation obligations. |
| `docs/_template/component.md` | Reusable knowledge-card template for deployable components. |
| `docs/guides/ansible-conventions.md` | Accurate description of the current component layout and script flow. |
| `docs/guides/offline-packaging.md` | Credential-free offline artifact and release guidance. |
| `docs/guides/test-environment.md` | Environment-neutral deployment validation prerequisites. |
| `TEST.md` | Manual deployment verification sequence using only current project scripts. |
| `README.md` | State the new single-node CPU AI Agent infrastructure direction without claiming component migration is complete. |

### Task 1: Add release-boundary regression coverage

**Files:**
- Create: `tests/__init__.py`
- Create: `tests/test_release_package.py`
- Modify: `package.sh:33-35`

- [ ] **Step 1: Write the failing package-exclusion test**

Create `tests/__init__.py` as an empty file. Create `tests/test_release_package.py` with:

```python
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReleasePackageTests(unittest.TestCase):
    def test_package_excludes_development_assets_and_python_caches(self):
        package = (ROOT / "package.sh").read_text(encoding="utf-8")

        for directive in (
            "--exclude=${ProjectName}/.git",
            "--exclude=${ProjectName}/docs",
            "--exclude=${ProjectName}/AGENTS.md",
            "--exclude=${ProjectName}/tests",
            "--exclude=__pycache__",
            "--exclude=*.pyc",
            "--exclude=*.pyo",
            "--exclude=.pytest_cache",
            "--exclude=${ProjectName}/*.tar.gz",
        ):
            self.assertIn(directive, package)
```

- [ ] **Step 2: Run the test and verify the expected failure**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_package_excludes_development_assets_and_python_caches -v
```

Expected: `FAIL` because `package.sh` only excludes `${ProjectName}/.git`.

- [ ] **Step 3: Add only development-asset exclusions to `package.sh`**

Replace the `gtar` invocation with:

```bash
gtar zcf $package \
    --exclude=${ProjectName}/.git \
    --exclude=${ProjectName}/docs \
    --exclude=${ProjectName}/AGENTS.md \
    --exclude=${ProjectName}/tests \
    --exclude=__pycache__ \
    --exclude=*.pyc \
    --exclude=*.pyo \
    --exclude=.pytest_cache \
    --exclude=${ProjectName}/*.tar.gz \
    ${ProjectName}
```

Do not alter `ProjectName`, `version`, archive location, `current_revision` handling, or commands before and after this invocation.

- [ ] **Step 4: Run the package test and retain the green result**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_package_excludes_development_assets_and_python_caches -v
```

Expected: `1 passed`.

- [ ] **Step 5: Commit the tested package boundary change**

Run:

```bash
git add package.sh tests/__init__.py tests/test_release_package.py
git commit -m "test: cover release package exclusions"
```

Expected: one commit containing only the package exclusion change and its regression test.

### Task 2: Add archive-content verifier with test-first coverage

**Files:**
- Modify: `tests/test_release_package.py`
- Create: `tools/verify_release.sh`

- [ ] **Step 1: Extend the test with the failing verifier contract**

Append this method inside `ReleasePackageTests`:

```python
    def test_release_verifier_checks_all_development_asset_prefixes(self):
        verifier = (ROOT / "tools" / "verify_release.sh").read_text(encoding="utf-8")

        for required in (
            '"${ProjectName}/docs/"',
            '"${ProjectName}/AGENTS.md"',
            '"${ProjectName}/.git/"',
            '"${ProjectName}/tests/"',
            '"${ProjectName}/.pytest_cache/"',
            "bash \"$DEPLOY_ROOT/package.sh\"",
            "tar tzf \"$package\"",
            "'/__pycache/'",
            r"'\.pyc$'",
            r"'\.pyo$'",
        ):
            self.assertIn(required, verifier)

        self.assertNotIn("infra-access", verifier)
```

- [ ] **Step 2: Run the test and verify the expected failure**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_release_verifier_checks_all_development_asset_prefixes -v
```

Expected: `FAIL` with `FileNotFoundError` because `tools/verify_release.sh` does not exist.

- [ ] **Step 3: Implement `tools/verify_release.sh`**

Create an executable `tools/verify_release.sh` with:

```bash
#!/usr/bin/env bash
###
# 发布包边界断言
# 用法: bash tools/verify_release.sh [path/to/InfraAI-xxx.tar.gz]
###
set -eo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"
DEPLOY_ROOT=$(cd .. && pwd)
ProjectName=$(basename "$DEPLOY_ROOT")

DENY_PREFIXES=(
  "${ProjectName}/docs/"
  "${ProjectName}/AGENTS.md"
  "${ProjectName}/.git/"
  "${ProjectName}/tests/"
  "${ProjectName}/.pytest_cache/"
)

if [ $# -gt 0 ]; then
  package="$1"
else
  echo "[verify] No package given, building latest via package.sh ..."
  bash "$DEPLOY_ROOT/package.sh" >/dev/null
  package="$DEPLOY_ROOT/${ProjectName}-latest.tar.gz"
fi

if [ ! -f "$package" ]; then
  echo "[verify] ERROR: package not found: $package" >&2
  exit 1
fi

echo "[verify] Inspecting: $package"
listing=$(tar tzf "$package")
violations=0

for prefix in "${DENY_PREFIXES[@]}"; do
  if echo "$listing" | grep -q "^${prefix}"; then
    echo "[verify] FAIL: forbidden entry present -> ${prefix}" >&2
    echo "$listing" | grep "^${prefix}" | head -5 >&2
    violations=$((violations + 1))
  fi
done

for pattern in '/__pycache__/' '\.pyc$' '\.pyo$'; do
  if echo "$listing" | grep -Eq "$pattern"; then
    echo "[verify] FAIL: development cache present -> ${pattern}" >&2
    violations=$((violations + 1))
  fi
done

if [ "$violations" -ne 0 ]; then
  echo "[verify] Release boundary broken: $violations violation(s)." >&2
  exit 1
fi

echo "[verify] OK: release package excludes development assets."
```

Run:

```bash
chmod +x tools/verify_release.sh
```

- [ ] **Step 4: Run the verifier test and archive-content verification**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_release_verifier_checks_all_development_asset_prefixes -v
bash tools/verify_release.sh
```

Expected: the test reports `1 passed`; the verifier prints `[verify] OK: release package excludes development assets.` and exits zero.

- [ ] **Step 5: Commit the verifier and its regression contract**

Run:

```bash
git add tools/verify_release.sh tests/test_release_package.py
git commit -m "feat: verify release package boundaries"
```

Expected: one commit containing the verifier and its test coverage.

### Task 3: Add Coding Agent rules and development documentation

**Files:**
- Modify: `tests/test_release_package.py`
- Create: `AGENTS.md`
- Create: `docs/_template/component.md`
- Create: `docs/guides/ansible-conventions.md`
- Create: `docs/guides/offline-packaging.md`
- Create: `docs/guides/test-environment.md`
- Create: `TEST.md`

- [ ] **Step 1: Add the failing governance-reference test**

Append this method inside `ReleasePackageTests`:

```python
    def test_agent_governance_references_existing_project_documents(self):
        agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")

        for path in (
            "tools/verify_release.sh",
            "docs/_template/component.md",
            "docs/guides/ansible-conventions.md",
            "docs/guides/offline-packaging.md",
            "docs/guides/test-environment.md",
        ):
            self.assertIn(path, agents)
            self.assertTrue((ROOT / path).is_file(), path)
```

- [ ] **Step 2: Run the test and verify the expected failure**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_agent_governance_references_existing_project_documents -v
```

Expected: `FAIL` with `FileNotFoundError` because `AGENTS.md` is absent.

- [ ] **Step 3: Create the Agent rules**

Create `AGENTS.md` with:

```markdown
# AGENTS.md - AI 协作规范

InfraAI 以 Coding Agent 为主要协作方式维护。当前目标是演进为单节点 CPU AI Agent 开发基础设施；GPU 清理和 CPU 组件迁移必须经过独立设计与实施，不得在日常治理改动中混入。

## 发包边界

- 除非用户明确要求，不得修改 `modules.list`、`install.sh`、`download.sh` 的组件遍历和状态机逻辑。
- `package.sh` 生成 `InfraAI-<version>.tar.gz`。`docs/`、`AGENTS.md`、`tests/`、Git 元数据和 Python 缓存不得进入发布包。
- 修改打包或部署相关文件后，必须运行 `bash tools/verify_release.sh`。

## 目录职责

| 路径 | 职责 | 是否进发布包 |
| --- | --- | --- |
| `modules/<name>/` | 可执行 Ansible 部署逻辑 | 是 |
| `ansible/`、`config/`、`utils/` | 部署配置和运行支撑 | 是 |
| `tools/verify_release.sh` | 发布包边界校验 | 是 |
| `docs/` | 开发过程知识和组件知识卡 | 否 |
| `tests/` | 本地自动化回归测试 | 否 |
| `AGENTS.md` | Coding Agent 协作规则 | 否 |

## 知识与代码同步

- 修改 `modules/<name>/` 时，同步更新或新建 `docs/components/<name>/` 下的知识卡。
- 编译、制包、升级或排错完成后，按 `docs/_template/component.md` 记录可复用结论。
- 新增组件前阅读 `docs/guides/ansible-conventions.md`，并同步更新 `README.md`、`modules.list` 和对应知识卡。
- 离线物料变更遵循 `docs/guides/offline-packaging.md`；不要把凭据、节点 IP、账号或密码写入仓库。

## 提交前检查

1. 确认改动没有越过本次任务授权的发布边界。
2. 运行 `python3 -m pytest tests -v`。
3. 运行 `bash tools/verify_release.sh`。
4. 确认组件逻辑与知识卡、README 版本信息保持一致。

## 参考

- Ansible 约定：`docs/guides/ansible-conventions.md`
- 离线制包：`docs/guides/offline-packaging.md`
- 测试环境：`docs/guides/test-environment.md`
```

- [ ] **Step 4: Create the documentation files**

Create `docs/_template/component.md` with:

```markdown
# <组件名> 知识卡

> 部署逻辑：`modules/<组件名>/`；本文件记录开发过程知识，不进入发布包。

## 版本现状

- 当前发布版本：
- 版本定义位置：
- 支持架构：
- 上游来源：

## 离线物料

- 产物名称：
- 包内目录布局：
- 校验方式：

## 部署与升级

- 数据目录和持久化路径：
- 升级步骤：
- 回滚方式：

## 排错

- 现象：
- 根因：
- 处置：
```

Create `docs/guides/ansible-conventions.md` with:

```markdown
# 本仓 Ansible 约定

## 组件目录

`modules/<组件>/` 通常使用以下文件：

- `vars.yaml`：版本、包名和部署目录变量。
- `download.yaml`：离线物料下载任务。
- `deploy.yaml`：`install.sh` 调用的部署入口。
- `install_*.yaml`：具体安装任务。
- `pre_check.yaml`、`post_check.yaml`：部署前后校验。
- `uninstall.yaml`：卸载任务。
- `template/`：服务、配置和启动脚本模板。

## 执行链路

1. `prepare.sh` 安装部署控制端所需工具，并写入下载目录和下载地址。
2. `configure.sh` 读取未注释的 `modules.list` 条目，调用 `config/configure.py` 并生成 inventory。
3. `download.sh` 对每个组件执行 `download.yaml`，以 `mark_done_download` 标记已下载物料。
4. `install.sh` 对每个组件执行 `deploy.yaml --skip-tags=download`，以 `status.json` 支持断点续跑。

## 新增组件

1. 在 `modules/<组件>/` 建立与现有组件一致的 playbook 结构。
2. 将组件加入 `modules.list`，并在需要时补充 inventory 变量。
3. 更新 `README.md` 的组件清单。
4. 从 `docs/_template/component.md` 创建 `docs/components/<组件>/` 的知识卡。
5. 运行对应测试和 `bash tools/verify_release.sh`。
```

Create `docs/guides/offline-packaging.md` with:

```markdown
# 离线制包与发布规约

## 物料要求

- 使用稳定且可追溯的预编译离线产物。
- 文件名必须包含组件名、目标架构和版本，例如 `<name>-<arch>-<version>.tar.gz`。
- 在组件 `vars.yaml` 中记录与实际文件名一致的版本和包名。
- 上传位置必须与 `utils/base.sh` 中的 `DOWNLOAD_URL` 以及组件 `download.yaml` 使用方式一致。

## 验证顺序

1. 解压检查目录结构、可执行文件和版本输出。
2. 在目标架构的测试机器上通过真实部署流程验证。
3. 记录 sha256、文件大小和已验证架构到组件知识卡。
4. 更新 `vars.yaml`、`README.md` 和组件知识卡。
5. 运行 `bash tools/verify_release.sh`。

## 凭据边界

不要提交对象存储凭据、访问令牌、节点 IP、账号或密码。需要上传或远程验证时，先确认操作者已在环境外配置访问权限。
```

Create `docs/guides/test-environment.md` with:

````markdown
# 测试环境约定

## 部署前置条件

- 目标机器为本次任务明确授权的 Linux 单节点。
- 部署账号具备免密 sudo 权限。
- 控制端到目标机器的 SSH 免密登录已由操作者配置。
- `conf.yaml` 的 `nodes` 和 `dirs` 使用目标环境真实值；不得将真实地址或凭据提交到仓库。

## 本地质量检查

在不连接目标机器的情况下，运行：

```bash
python3 -m pytest tests -v
bash tools/verify_release.sh
```

## 部署验证

完成本地质量检查后，按 `TEST.md` 的顺序执行准备、配置、下载、安装和组件专属检查。
````

Create `TEST.md` with:

````markdown
# 部署验证

## 安装

```bash
tar zxf InfraAI-latest.tar.gz
cd InfraAI

cat > conf.yaml <<'EOF'
nodes:
- <deployment-node-ip>

dirs:
- <data-disk-mount-path>
EOF

vim modules.list
bash prepare.sh
bash configure.sh
bash download.sh
time bash install.sh
```

## 检查

```bash
cat status.json
find modules -name '*.service' -print
```

按所选组件的知识卡补充服务健康检查。不要在本文档记录真实节点地址、账号或密码。
````

- [ ] **Step 5: Run the governance test and documentation checks**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_agent_governance_references_existing_project_documents -v
rg -n '192\.168\.|ssh infra-|access[_ -]?key|secret[_ -]?key|password' AGENTS.md docs TEST.md
```

Expected: the pytest command reports `1 passed`; `rg` returns no matches.

- [ ] **Step 6: Commit the Agent rules and documentation**

Run:

```bash
git add AGENTS.md TEST.md docs/_template/component.md docs/guides docs/superpowers/specs/2026-11-05-agent-governance-design.md tests/test_release_package.py
git commit -m "docs: add agent governance conventions"
```

Expected: one commit containing only governance documentation and its reference test.

### Task 4: Align the user-facing project description and run the complete gate

**Files:**
- Modify: `README.md:1-28`
- Modify: `tests/test_release_package.py`

- [ ] **Step 1: Add the failing README positioning test**

Append this method inside `ReleasePackageTests`:

```python
    def test_readme_states_cpu_agent_infrastructure_direction(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")

        self.assertIn("单节点 CPU", readme)
        self.assertIn("AI Agent", readme)
        self.assertIn("后续阶段", readme)
```

- [ ] **Step 2: Run the test and verify the expected failure**

Run:

```bash
python3 -m pytest tests/test_release_package.py::ReleasePackageTests::test_readme_states_cpu_agent_infrastructure_direction -v
```

Expected: `FAIL` because the current README describes AI/ML and GPU infrastructure instead.

- [ ] **Step 3: Replace only the README overview and feature section**

Replace the content from `# InfraAI` through the line before `## 使用说明` with:

```markdown
# InfraAI

## 项目概述

InfraAI 用于在 Linux 单节点 CPU 机器上部署 AI Agent 开发需要的基础设施。工程通过 Ansible、Shell 和 Python 脚本管理系统初始化、运行环境和可观测服务的离线部署。

当前仓库仍包含历史 GPU 和本地模型部署模块。本阶段仅建立 Coding Agent 协作与质量治理能力；GPU 清理以及 Docker、Python、系统初始化、Langfuse 等 CPU 组件迁移将在后续阶段独立实施。

## 当前工程能力

- 使用 Ansible、Shell 和 Python 脚本编排部署。
- 通过 `modules.list` 选择组件，并支持下载与安装断点续跑。
- 使用 `package.sh` 生成离线部署包。
- 使用 `bash tools/verify_release.sh` 校验发布包不包含开发资产。
```

Leave `## 使用说明` and all subsequent component tables unchanged; this task does not remove or rename legacy components.

- [ ] **Step 4: Run all automated and archive-content checks**

Run:

```bash
python3 -m pytest tests -v
bash tools/verify_release.sh
git diff --check
git status --short
```

Expected: all tests pass, the verifier prints its success message, `git diff --check` emits no output, and the status contains only files named in this plan plus any pre-existing user changes.

- [ ] **Step 5: Commit the final documentation alignment**

Run:

```bash
git add README.md tests/test_release_package.py
git commit -m "docs: clarify InfraAI CPU agent direction"
```

Expected: one commit containing only README positioning and its regression test.

## Final Verification

- [ ] Run `python3 -m pytest tests -v`.
- [ ] Run `bash tools/verify_release.sh`.
- [ ] Run `tar tzf InfraAI-latest.tar.gz | rg '^(InfraAI/(docs/|AGENTS\.md|tests/|\.git/|\.pytest_cache/)|.*(__pycache__/|\.pyc$|\.pyo$))'` and verify it produces no output.
- [ ] Confirm `git diff --name-only` does not include `modules.list`, `install.sh`, `download.sh`, `conf.yaml`, `ansible/`, or any `modules/` path.
