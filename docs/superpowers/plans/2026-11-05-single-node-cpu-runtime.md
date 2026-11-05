# Single-Node CPU Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在一台 Linux x86_64 CPU 节点上离线部署完整 Langfuse 观测运行时，默认提供 HTTP 入口，并支持明确失败、不降级的可选 ACME HTTPS。

**Architecture:** 新建一个 `modules/langfuse/` 组件，统一管理 PostgreSQL、Redis、ClickHouse、MinIO、Langfuse Web/Worker 和 Caddy；每个服务有独立 systemd unit。沿用现有库存生成、离线下载、部署目录与发布门禁；容器执行前台 `docker run`，Redis/ClickHouse 直接执行本地二进制。先准备并锁定实际制品，再实现配置、服务和验收，最后单独申请实机修改授权。

**Tech Stack:** Python 3 标准库、pytest、PyYAML、Jinja2、Ansible、Bash、systemd、Docker、PostgreSQL、Redis、ClickHouse、MinIO、Langfuse v3、Caddy、OTLP HTTP/JSON。

---

## 执行范围与已确认约束

设计依据：`docs/superpowers/specs/2026-11-05-single-node-cpu-runtime-design.md`，批准日期 2026-11-05。

当前工作树：`.worktrees/cpu-runtime-design`，分支 `feat/cpu-runtime-design`。开始执行时检查 `git status --short --branch`，保留已有用户改动。本文只安排实施，不声称已经准备制品或通过运行时验收。

1. 本期仅交付观测运行时，不部署 Agent、模型推理、GPU 或 Docker Compose。
2. 组件仅允许一台 Linux x86_64 节点。下载按目标架构选择，控制机可以是 macOS/arm64。
3. 所有运行时监听器使用 `0.0.0.0`。不修改防火墙、DNS、系统代理或公共网络策略。
4. 安装只使用已校验的本地制品，所有 `docker run` 使用 `--pull=never`。
5. 数据位于 `{{ data_dirs[0] }}/langfuse/`；部署程序、配置和密钥位于 `{{ base_deploy_dir }}/langfuse/`；日志沿用 `base_log_dir`。
6. `secrets.env` 只在目标首次生成，权限 `0600`，父目录 `0700`，不输出、不回传、不进入库存、源码或发布包。
7. 任何部署/发布行为变更提交前都运行 `python3 -m pytest tests -v` 和 `bash tools/verify_release.sh`。红灯只存在于任务内部，不提交导致整套测试失败的中间状态。
8. 用户本次要求编写计划，没有授权代码提交、修改 `modules.list` 或部署远程机器。执行时提交仍需用户授权；文中提交点是可选的检查点。
9. 保留 `install.sh`、`download.sh` 的选择、排序和断点状态语义。模块可以通过直接 Ansible 命令完整配置、下载、安装和重入。任务 12 说明接入 `modules.list` 的授权边界。
10. `single-x86` 验收必须在制品和本地验证完成后单独获得明确的主机修改授权。

## 仓库现状及接入策略

现有 `config/configure.py` 只注册 `base`、`docker`、`registry`；`configure.sh` 遍历 `modules.list` 执行配置。`ansible/gen.py` 将 `ansible/inventory/hosts/` 和 `ansible/inventory/vars/` 合并成库存。不要手工提交含真实节点信息的生成库存。

现有 `download.sh` 使用模块级下载标记，可能跳过已经下载过的组件；因此新增模块必须在安装预检中重新检查所有文件和 SHA-256。直接调用新增 `download.yaml` 能修复缺件，不改共享下载状态机。

`modules.list` 当前顺序是 `base`、`docker`、`registry`，Python/Qdrant 是注释项。Langfuse 不依赖 registry。没有启用授权时，保持这个文件不变，通过以下模块命令接入：

```bash
PYTHONPATH=. python3 config/configure.py -c base
PYTHONPATH=. python3 config/configure.py -c docker
PYTHONPATH=. python3 config/configure.py -c langfuse
python3 ansible/gen.py inventory
ansible-playbook -i ansible/inventory.yaml modules/langfuse/download.yaml
ansible-playbook -i ansible/inventory.yaml modules/langfuse/deploy.yaml --skip-tags download
```

最后两条会下载制品或修改目标，只在各自阶段的授权与前置条件满足后执行。直接 Ansible 路径不会重写 `status.json`，也不受 `install.sh` 的 `state=finish` 限制。控制端安装 Ansible/Python 和目标 Docker 的既有流程属于前置环境；不要借本任务重写 `prepare.sh` 或承诺该脚本已完全离线。

## 文件责任与接口

| 路径 | 动作与单一责任 |
| --- | --- |
| `conf.yaml` | 增加非秘密 `langfuse` 配置示例；域名由操作者填写 |
| `config/langfuse.py` | 配置默认值与严格校验，返回节点列表和非秘密设置 |
| `config/configure.py` | 注册 `_config_langfuse`，将设置写入库存 |
| `ansible/inventory/vars/langfuse.yaml` | 组件默认端口/TLS 参数，不放地址和密钥 |
| `ansible/inventory/hosts/langfuse` | 配置阶段生成，不提交真实主机内容 |
| `modules/langfuse/vars.yaml` | 固定版本、实际 SHA-256、制品元数据、程序/数据路径、unit 列表 |
| `modules/langfuse/download.yaml` | 从配置的 `download_url` 下载并核验六个制品 |
| `modules/langfuse/pre_check.yaml` | 验证目标、制品、端口、Docker、已有数据版本和权限 |
| `modules/langfuse/deploy.yaml` | 按顺序导入下载、预检、安装、初始化、应用、入口、后检 |
| `modules/langfuse/install_runtime.yaml` | 分发制品、创建目录、加载镜像、安装二进制和 unit |
| `modules/langfuse/start_dependencies.yaml` | 启动四项数据服务并核验健康 |
| `modules/langfuse/initialize.yaml` | 幂等完成数据库、MinIO bucket/IAM 初始化 |
| `modules/langfuse/start_langfuse.yaml` | 健康门禁后启动 Web，再启动 Worker |
| `modules/langfuse/start_caddy.yaml` | Web 就绪后验证 Caddy 配置并启动入口 |
| `modules/langfuse/post_check.yaml` | systemd、依赖、HTTP/HTTPS、端到端 trace 验收 |
| `modules/langfuse/uninstall.yaml` | 显式开关下停止/禁用服务，只移除 unit 和容器 |
| `modules/langfuse/tasks/handlers.yaml` | 按直接依赖处理配置变更，避免无关重启 |
| `modules/langfuse/template/container-start.sh.j2` | 前台容器命令、信号传递、日志和数据挂载 |
| `modules/langfuse/template/container.service.j2` | 五个容器 unit 的共同生命周期 |
| `modules/langfuse/template/native.service.j2` | Redis、ClickHouse 本地进程生命周期 |
| `modules/langfuse/template/redis.conf.j2` | 监听、AOF、noeviction、鉴权 |
| `modules/langfuse/template/clickhouse-config.xml.j2` | 单机存储、端口、日志与 query_log |
| `modules/langfuse/template/clickhouse-users.xml.j2` | 专用账户、密码哈希、权限与单机用户配置 |
| `modules/langfuse/template/Caddyfile.j2` | HTTP 默认入口/显式 ACME TLS、反向代理 |
| `modules/langfuse/template/runtime.env.j2` | 非秘密端点和 Langfuse 运行参数 |
| `modules/langfuse/files/generate_secrets.py` | 首次原子生成密钥、重入校验已有文件 |
| `modules/langfuse/files/runtime.py` | 目标端健康探测、初始化、应用环境生成 CLI |
| `modules/langfuse/files/check_trace.py` | 标准库 OTLP 写入和 Public API 回查 CLI |
| `modules/langfuse/files/minio-init.sh` | 在已加载的 MinIO 镜像内执行 mc 初始化 |
| `tools/langfuse/package_artifacts.py` | 联网制品准备环境打包、校验、生成锁定数据 |
| `tests/test_langfuse_config.py` | 配置映射、严格校验、库存重入 |
| `tests/test_langfuse_artifacts.py` | 固定版本、制品/checksum、下载阶段边界 |
| `tests/test_langfuse_templates.py` | Jinja 渲染与 shell/systemd/Caddy/Redis/ClickHouse 合约 |
| `tests/test_langfuse_secrets.py` | 密钥原子生成、权限、重入、无输出 |
| `tests/test_langfuse_runtime.py` | 健康门禁、初始化失败/重试、脱敏错误 |
| `tests/test_langfuse_trace.py` | OTLP 请求与父子 Span 回查，使用本地假 HTTP 服务 |
| `tests/test_release_package.py` | 发布包含运行时资产，排除开发资产；更新过期文档断言 |
| `docs/components/langfuse/langfuse.md` | 基于组件模板的知识卡与真实制品表 |
| `README.md`、`docs/guides/*.md`、`TEST.md` | 能力说明、离线准备、运行与验收步骤 |

CLI 使用 Python 标准库，目标不需要 pip、SDK、requests、boto3 或额外 OTLP collector。Python 模块文件按路径加载测试，避免 `modules/` 与现有包产生名称冲突。

## 固定参数与执行门禁

任务 1 采用以下明确的上游版本作为制品准备输入，不使用浮动标签：

| 服务 | 版本/镜像引用 | 发布制品文件名 |
| --- | --- | --- |
| PostgreSQL | `docker.io/library/postgres:17.6` | `postgresql-image-x86_64-17.6.tar.gz` |
| MinIO | `docker.io/minio/minio:RELEASE.2025-04-22T22-12-26Z` | `minio-image-x86_64-RELEASE.2025-04-22T22-12-26Z.tar.gz` |
| Langfuse | `docker.io/langfuse/langfuse:3.106.0`、`docker.io/langfuse/langfuse-worker:3.106.0` | `langfuse-images-x86_64-3.106.0.tar.gz` |
| Caddy | `docker.io/library/caddy:2.10.2` | `caddy-image-x86_64-2.10.2.tar.gz` |
| Redis | `7.2.6`，构建原生 `redis-server` 与 `redis-cli` | `redis-server-x86_64-7.2.6.tar.gz` |
| ClickHouse | `25.3.6.56`，官方 x86_64 static binary | `clickhouse-x86_64-25.3.6.56.tar.gz` |

这里固定的是准备输入，不代表六个制品已经存在、镜像 digest 已核对或兼容性测试已完成。任务 1 必须检查标签可用性、架构、镜像内工具、二进制运行和 Langfuse 迁移。某个输入不可用时停止该任务并说明具体原因，先更新制品决策和知识卡，再继续；禁止静默改为 `latest`、`:3` 或另一个版本。

自制 tar.gz 的 SHA-256 只能从最终字节计算，不能抄用上游 source tarball 或 image digest。任务 1 生成实际校验和并写入 `vars.yaml` 和知识卡后，任务 3 才能通过。开发实现可以分批推进，但没有实际制品不得宣称“离线部署已完成”。

已核对的 Langfuse v3.106.0 上游契约：

- `web/src/initialize.ts` 支持 `LANGFUSE_INIT_*` 创建组织、项目、初始管理员和固定 API Key，重复执行使用 upsert/已有记录判断。
- `web/src/pages/api/public/otel/v1/traces/index.ts` 支持 `application/json`，接口路径 `/api/public/otel/v1/traces`。
- `web/src/features/otel/server/OtelIngestionProcessor.ts::parseId` 接受十六进制字符串 ID；因此 CLI 不额外转换成 base64。
- Web 就绪路径 `/api/public/ready`，健康路径 `/api/public/health`；Worker 为 `/api/ready`、`/api/health`，任务 1/8 再用所选镜像实际验证。
- 参考代码：`https://github.com/langfuse/langfuse/tree/v3.106.0`。只参考其连接和初始化约定，不引入上游 Compose 部署。

## Task 1: 准备六个真实制品并锁定版本、架构和校验和

**Files:**
- Create: `tools/langfuse/package_artifacts.py`
- Create: `tests/test_langfuse_artifacts.py`
- Create: `modules/langfuse/vars.yaml`
- Create: `docs/components/langfuse/langfuse.md`

- [ ] **Step 1: 编写打包结果合约测试。**

在 `tests/test_langfuse_artifacts.py` 中建立 `ROOT` 和制品合约：

```python
import re
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / "modules" / "langfuse"

def test_release_artifacts_have_real_checksums():
    values = yaml.safe_load((MODULE / "vars.yaml").read_text())
    artifacts = values["langfuse_artifacts"]
    assert set(artifacts) == {
        "postgresql", "minio", "langfuse", "caddy", "redis", "clickhouse"
    }
    for entry in artifacts.values():
        assert entry["arch"] == "x86_64"
        assert entry["version"] in entry["filename"]
        assert re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
        assert len(set(entry["sha256"])) > 1
        assert entry["kind"] in {"docker", "native"}
    assert len(artifacts["langfuse"]["images"]) == 2
    assert all(
        image["reference"].endswith(":3.106.0")
        for image in artifacts["langfuse"]["images"]
    )
```

Run: `python3 -m pytest tests/test_langfuse_artifacts.py -v`。
Expected: 文件不存在或没有制品声明而失败。

- [ ] **Step 2: 实现只在联网制品准备机执行的打包 CLI。**

接口固定为：

```text
python3 tools/langfuse/package_artifacts.py
    --arch x86_64
    --native-dir /absolute/native-input
    --output-dir /absolute/offline-output
    --metadata /absolute/offline-output/artifacts.yaml
```

参数通过 `argparse` 定义，所有路径必须绝对路径；创建输出目录前校验父目录。CLI 不调用 SSH、不上传、不修改目标。镜像使用以下过程，`subprocess.run` 使用参数列表，不拼接 shell 字符串：

```python
IMAGE_GROUPS = {
    "postgresql": ["docker.io/library/postgres:17.6"],
    "minio": ["docker.io/minio/minio:RELEASE.2025-04-22T22-12-26Z"],
    "langfuse": [
        "docker.io/langfuse/langfuse:3.106.0",
        "docker.io/langfuse/langfuse-worker:3.106.0",
    ],
    "caddy": ["docker.io/library/caddy:2.10.2"],
}

# 对每个 reference 执行；禁止使用控制机默认平台。
subprocess.run(
    ["docker", "pull", "--platform", "linux/amd64", reference], check=True
)
inspection = json.loads(subprocess.check_output(
    ["docker", "image", "inspect", reference], text=True
))[0]
if inspection["Os"] != "linux" or inspection["Architecture"] != "amd64":
    raise RuntimeError("artifact_platform_mismatch")
```

每组 `docker save` 输出到临时 tar，再用 `gzip.GzipFile(filename="", mtime=0)` 压缩；压缩完成后原子 rename。记录每个镜像的 `reference`、`image_id`、`repo_digest`、`uid`、`gid`，不把临时绝对路径写入制品锁定值。SHA-256 使用：

```python
def sha256_file(path):
    import hashlib
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()
```

Redis 输入目录必须含 `redis-server`、`redis-cli`；ClickHouse 输入必须含 `clickhouse`。原生 tar 仅打包这三个执行文件及许可证，文件位于归档根目录。拒绝路径穿越、绝对路径和指向外部的符号链接。

- [ ] **Step 3: 在隔离的制品准备环境构建和检查原生输入。**

Redis 获取 `https://download.redis.io/releases/redis-7.2.6.tar.gz`，核对官方 release source，使用兼容目标发行版的 x86_64 Linux 构建机执行：

```bash
make -C redis-7.2.6 -j2 BUILD_TLS=no
redis-7.2.6/src/redis-server --version
redis-7.2.6/src/redis-cli --version
ldd redis-7.2.6/src/redis-server
ldd redis-7.2.6/src/redis-cli
```

记录 glibc/动态库要求，并在目标支持的最低发行版容器中实际执行两个二进制。若存在目标缺少的库，改为兼容构建或完全静态构建后重新验证；不在安装阶段下载系统库。

ClickHouse 使用官方 `clickhouse-common-static-25.3.6.56-amd64.tgz` 发行物，核对官方校验和，提取其中 `usr/bin/clickhouse`：

```bash
clickhouse version
file clickhouse
```

Expected: 精确版本匹配，ELF x86_64。保留上游 source、校验记录和许可证在制品准备目录；最终 module 只接收声明的六个归档。

- [ ] **Step 4: 核验镜像内的运行工具与文件归属。**

在可丢弃的 x86_64 制品准备机确认以下命令成功：

```bash
docker run --rm --pull=never --entrypoint postgres docker.io/library/postgres:17.6 --version
docker run --rm --pull=never --entrypoint /usr/bin/mc docker.io/minio/minio:RELEASE.2025-04-22T22-12-26Z --version
docker run --rm --pull=never --entrypoint caddy docker.io/library/caddy:2.10.2 version
docker run --rm --pull=never --entrypoint id docker.io/library/postgres:17.6 postgres
docker run --rm --pull=never --entrypoint id docker.io/langfuse/langfuse:3.106.0
docker run --rm --pull=never --entrypoint id docker.io/langfuse/langfuse-worker:3.106.0
```

`mc` 缺失则本任务失败，不能到目标再联网补装。记录 PostgreSQL/MinIO 数据目录 uid/gid 和 Langfuse 镜像启动方式；安装按照实际值创建目录，不照搬已有模块的 `0754` 配置权限。

- [ ] **Step 5: 生成实际归档、制品元数据和知识卡。**

Run 打包 CLI，将生成的 `artifacts.yaml` 中完整 `langfuse_artifacts` mapping 写入 `modules/langfuse/vars.yaml`，知识卡写入同一批六个实际 SHA-256。元数据示例的字段结构为：

```python
artifact = {
    "filename": filename,
    "version": version,
    "arch": "x86_64",
    "kind": kind,
    "sha256": sha256_file(final_archive),
    "images": inspected_images if kind == "docker" else [],
}
```

不要往仓库放归档、真实部署地址或准备环境凭据。知识卡此时说明“制品已生成，服务实现尚未完成”，后续每个任务更新对应部署流和验证记录。

- [ ] **Step 6: 校验输出并形成第一检查点。**

Run: `python3 -m pytest tests/test_langfuse_artifacts.py -v`，Expected: PASS。
然后运行完整 pytest 和发布门禁。只有完整通过才允许在用户授权提交后提交：
`build: pin offline Langfuse runtime artifacts`。

## Task 2: 配置映射、严格单节点限制和库存重入

**Files:**
- Create: `config/langfuse.py`
- Modify: `config/configure.py`
- Modify: `conf.yaml`
- Create: `ansible/inventory/vars/langfuse.yaml`
- Create: `tests/test_langfuse_config.py`

- [ ] **Step 1: 编写纯配置测试。**

```python
import pytest
from config.langfuse import normalize_langfuse

def test_default_http_and_single_node():
    nodes, settings = normalize_langfuse({
        "nodes": ["test-node"],
        "langfuse": {"domain": "runtime.example.test"},
    })
    assert nodes == ["test-node"]
    assert settings["tls_enabled"] is False
    assert settings["redis_port"] == 6380
    assert settings["clickhouse_native_port"] == 19000
    assert settings["http_port"] == 80
    assert settings["web_port"] == 3000

@pytest.mark.parametrize("nodes", [[], ["one", "two"]])
def test_rejects_invalid_node_count(nodes):
    with pytest.raises(ValueError, match="exactly one"):
        normalize_langfuse({
            "nodes": nodes, "langfuse": {"domain": "runtime.example.test"}
        })

@pytest.mark.parametrize("value", ["false", 0, None])
def test_tls_requires_yaml_boolean(value):
    with pytest.raises(ValueError, match="tls_enabled"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {"domain": "runtime.example.test", "tls_enabled": value},
        })

@pytest.mark.parametrize("domain", ["", "http://example.test", "a/b", "x\nz"])
def test_rejects_invalid_domain(domain):
    with pytest.raises(ValueError, match="domain"):
        normalize_langfuse({
            "nodes": ["test-node"], "langfuse": {"domain": domain}
        })
```

补充端口越界、布尔伪装成端口、字符串端口、端口重复、未知字段、非 mapping、非法节点类型和 `dirs=[]` 的用例。使用临时库存验证写入两次结果相同、域名/端口变更生效，`password`/`secret` 不出现在写入值中。

Run: `python3 -m pytest tests/test_langfuse_config.py -v`，Expected: import error。

- [ ] **Step 2: 实现规范化函数。**

`config/langfuse.py` 定义 `normalize_langfuse(conf) -> tuple[list[str], dict]`：

```python
import re

DEFAULTS = {
    "tls_enabled": False,
    "http_port": 80,
    "https_port": 443,
    "web_port": 3000,
    "worker_port": 3030,
    "postgres_port": 5432,
    "redis_port": 6380,
    "clickhouse_http_port": 8123,
    "clickhouse_native_port": 19000,
    "minio_api_port": 9000,
    "minio_console_port": 9001,
}

def normalize_langfuse(conf):
    nodes = conf.get("nodes")
    if (not isinstance(nodes, list) or len(nodes) != 1
            or not isinstance(nodes[0], str) or not nodes[0].strip()
            or any(c.isspace() for c in nodes[0])):
        raise ValueError("langfuse requires exactly one runtime node")
    supplied = conf.get("langfuse")
    if not isinstance(supplied, dict):
        raise ValueError("langfuse must be a mapping")
    unknown = set(supplied) - set(DEFAULTS) - {"domain"}
    if unknown:
        raise ValueError("unknown langfuse settings: " + ",".join(sorted(unknown)))
    result = {**DEFAULTS, **supplied}
    domain = result.get("domain")
    if (not isinstance(domain, str) or len(domain) > 253
            or not re.fullmatch(
                r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?", domain
            )
            or any(not label or len(label) > 63
                   or label.startswith("-") or label.endswith("-")
                   for label in domain.split("."))):
        raise ValueError("langfuse.domain must be a hostname without scheme or port")
    if type(result["tls_enabled"]) is not bool:
        raise ValueError("langfuse.tls_enabled must be a YAML boolean")
    ports = []
    for key in DEFAULTS:
        if key.endswith("_port"):
            value = result[key]
            if type(value) is not int or not 1 <= value <= 65535:
                raise ValueError(f"langfuse.{key} must be an integer in 1..65535")
            ports.append(value)
    if len(set(ports)) != len(ports):
        raise ValueError("langfuse ports must be distinct")
    return nodes, result
```

`worker_port` 是独立 Worker 健康端口，默认 3030；其余公开设置与设计保持一致。域名合法性不等于 ACME 可用性，TLS 就绪必须由实际 HTTPS 检验。

- [ ] **Step 3: 注册库存配置方法。**

在 `config/configure.py` 增加导入和 `component_methods["langfuse"]`，方法如下：

```python
def _config_langfuse(self, nodes, kwargs=None):
    source = dict(self.conf_map)
    source["nodes"] = nodes
    runtime_nodes, settings = normalize_langfuse(source)
    if not self.conf_map.get("dirs"):
        raise ValueError("langfuse requires at least one data directory")
    values = ConfAnsibleInventory.get_vars_map()
    values.setdefault("langfuse", {})["langfuse_settings"] = settings
    self.conf_inventory.write_ansible_hosts("langfuse", runtime_nodes)
    ConfAnsibleInventory.write_vars_map(values)
```

验证完成后才写文件，失败不能留下部分库存。错误入口使用非零退出码，不记录秘密。CLI 定向执行用 `PYTHONPATH=.`，避免现有脚本导入环境差异。

- [ ] **Step 4: 增加非秘密默认配置。**

`conf.yaml` 增加：

```yaml
langfuse:
  domain: "" # 操作者填写域名；不预置实际环境地址
  tls_enabled: false
  http_port: 80
  https_port: 443
  web_port: 3000
  postgres_port: 5432
  redis_port: 6380
  clickhouse_http_port: 8123
  clickhouse_native_port: 19000
  minio_api_port: 9000
  minio_console_port: 9001
```

不改现有 `nodes`/`dirs` 的用户值，不生成真实 `hosts/langfuse` 到提交中。
`ansible/inventory/vars/langfuse.yaml` 放 `langfuse_defaults`（等于 `DEFAULTS`）；模块用
`langfuse_defaults | combine(langfuse_settings | default({}))` 取最终 `langfuse_config`。
`domain` 只来自生成的 `langfuse_settings`，模块没有内嵌域名。

- [ ] **Step 5: 绿灯、回归与库存行为检查。**

Run: `python3 -m pytest tests/test_langfuse_config.py -v`。
Expected: PASS；测试全部用 tmp_path/monkeypatch，不改真实库存。
运行完整 pytest 和发布门禁，更新知识卡配置字段。
授权提交点：`feat: configure single-node Langfuse inventory`。

## Task 3: 离线下载、安装预检与部署顺序

**Files:**
- Create: `modules/langfuse/download.yaml`
- Create: `modules/langfuse/pre_check.yaml`
- Create: `modules/langfuse/deploy.yaml`
- Modify: `modules/langfuse/vars.yaml`
- Modify: `tests/test_langfuse_artifacts.py`

- [ ] **Step 1: 增加部署顺序与下载边界测试。**

```python
def test_deploy_import_order():
    plays = yaml.safe_load((MODULE / "deploy.yaml").read_text())
    assert [play["import_playbook"] for play in plays] == [
        "download.yaml", "pre_check.yaml", "install_runtime.yaml",
        "start_dependencies.yaml", "initialize.yaml",
        "start_langfuse.yaml", "start_caddy.yaml", "post_check.yaml",
    ]

def test_download_uses_checksums_and_controller_connection():
    play = yaml.safe_load((MODULE / "download.yaml").read_text())[0]
    assert play["hosts"] == "localhost"
    assert play["connection"] == "local"
    assert "download" in play["tags"]
    tasks = play["tasks"]
    transfers = [task["ansible.builtin.get_url"] for task in tasks
                 if "ansible.builtin.get_url" in task]
    assert transfers
    assert all("sha256:" in item["checksum"] for item in transfers)
    assert all(item.get("validate_certs", True) for item in transfers)
```

Run: `python3 -m pytest tests/test_langfuse_artifacts.py -v`，Expected: 新增文件不存在。

- [ ] **Step 2: 编写下载 playbook。**

```yaml
- name: Download pinned Langfuse runtime artifacts
  hosts: localhost
  connection: local
  gather_facts: false
  tags: [download]
  vars_files: [vars.yaml]
  tasks:
    - name: Validate target inventory
      ansible.builtin.assert:
        that:
          - groups.get('langfuse', []) | length == 1
        fail_msg: Langfuse requires exactly one configured runtime node
    - name: Select supported target architecture
      ansible.builtin.set_fact:
        langfuse_target_arch: x86_64
    - name: Create artifact directory
      ansible.builtin.file:
        path: "{{ download_dir }}"
        state: directory
        mode: "0755"
    - name: Download and verify every runtime artifact
      ansible.builtin.get_url:
        url: "{{ download_url }}/{{ item.value.filename }}"
        dest: "{{ download_dir }}/{{ item.value.filename }}"
        checksum: "sha256:{{ item.value.sha256 }}"
        validate_certs: true
        mode: "0644"
      loop: "{{ langfuse_artifacts | dict2items }}"
```

本期仅声明 x86_64 制品；不读取控制机事实自动改成 arm64。目标架构在 `pre_check.yaml` 使用目标 `ansible_architecture` 拒绝。下载返回 checksum mismatch 时停止，不保留可安装的错误归档。

- [ ] **Step 3: 增加目标和本地制品预检。**

`pre_check.yaml` 的第一个 play 必须是 localhost 单节点断言，防止零节点库存导致目标 play 全部跳过却返回成功：

```yaml
- name: Reject empty or multi-node runtime inventory
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Require exactly one runtime target before any target play
      ansible.builtin.assert:
        that:
          - groups.get('langfuse', []) | length == 1
        fail_msg: Langfuse requires exactly one runtime node
```

第二个目标 play 使用 `hosts: langfuse`、`gather_facts: true`、`become: true`，按顺序执行：

```yaml
- name: Validate runtime target
  ansible.builtin.assert:
    that:
      - groups['langfuse'] | length == 1
      - ansible_system == 'Linux'
      - ansible_architecture == 'x86_64'
      - data_dirs | length > 0
      - langfuse_config.domain | default('') | length > 0
      - langfuse_config.tls_enabled is boolean
    fail_msg: Unsupported or incomplete single-node Langfuse configuration

- name: Validate local artifact bytes before changing target
  ansible.builtin.stat:
    path: "{{ download_dir }}/{{ item.value.filename }}"
    checksum_algorithm: sha256
    get_checksum: true
  delegate_to: localhost
  become: false
  register: langfuse_local_artifacts
  loop: "{{ langfuse_artifacts | dict2items }}"

- name: Reject missing or corrupt local artifacts
  ansible.builtin.assert:
    that:
      - item.stat.exists
      - item.stat.isreg | default(false)
      - item.stat.checksum | default('') == item.item.value.sha256
    fail_msg: Missing or invalid offline runtime artifact
  loop: "{{ langfuse_local_artifacts.results }}"
```

继续检查 `docker info`（非零明确失败）、目标 `/usr/bin/python3`、systemd、数据盘可写、
可用空间足够容纳全部归档/镜像/解压结果。采用明确的预检策略：
`langfuse_min_memory_mb: 8192`、`langfuse_min_disk_free_bytes: 21474836480`，
写入 module 变量；这是初始资源门禁，不是性能或数据容量承诺。
读取已有部署版本记录，拒绝未明确支持的数据库大版本变更。

端口检查使用目标 Python `socket.bind(("0.0.0.0", port))`。第一次部署要求端口空闲；重入只允许现有同名 unit/container 对应的监听，其他进程占用报 `port_conflict`，不 kill、不改端口。执行预检失败时尚未写任何数据或停止旧服务。

- [ ] **Step 4: 固定入口导入顺序和变量接口。**

`deploy.yaml` 仅按测试中的八项 `import_playbook` 排列。每个被导入文件使用相同 `vars_files: [vars.yaml]`，目标 play 显式 `hosts: langfuse`。

`vars.yaml` 增加以下路径和服务声明：

```yaml
langfuse_config: "{{ langfuse_defaults | combine(langfuse_settings | default({})) }}"
langfuse_home: "{{ base_deploy_dir }}/langfuse"
langfuse_data_dir: "{{ data_dirs[0] }}/langfuse"
langfuse_log_dir: "{{ base_log_dir }}/langfuse"
langfuse_units:
  - langfuse-postgresql.service
  - langfuse-redis.service
  - langfuse-clickhouse.service
  - langfuse-minio.service
  - langfuse-web.service
  - langfuse-worker.service
  - langfuse-caddy.service
```

不得在上述文件使用 `get_url` 下载之外的联网安装、镜像 pull、pip 或 Compose。

- [ ] **Step 5: 运行静态合约和语法检查。**

Run: `python3 -m pytest tests/test_langfuse_artifacts.py -v`。
安装后续 playbook 完成前只对 `download.yaml`、`pre_check.yaml` 做 syntax check；完整入口留到任务 12 验证，避免把缺失 import 文件当成通过。
知识卡更新制品、下载失败和预检错误。
完整回归通过后的授权提交点：`feat: validate offline Langfuse deployment inputs`。

## Task 4: 首次生成密钥，后续复用并保护秘密

**Files:**
- Create: `modules/langfuse/files/generate_secrets.py`
- Create: `tests/test_langfuse_secrets.py`
- Create: `modules/langfuse/install_runtime.yaml`（先加入目录与密钥任务）

- [ ] **Step 1: 编写原子生成与重入测试。**

用 `importlib.util.spec_from_file_location` 从文件路径加载模块，定义 fixture `secret_module`。测试契约：

```python
import contextlib
import io
import stat

def test_generation_is_private_and_idempotent(tmp_path, secret_module):
    path = tmp_path / "runtime" / "secrets.env"
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        secret_module.ensure_secrets(path)
        before = path.read_bytes()
        secret_module.ensure_secrets(path)
    assert path.read_bytes() == before
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert output.getvalue() == ""
    values = dict(line.split("=", 1) for line in before.decode().splitlines())
    assert len(values["ENCRYPTION_KEY"]) == 64
    assert values["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"].startswith("pk-lf-")
    assert values["LANGFUSE_INIT_PROJECT_SECRET_KEY"].startswith("sk-lf-")
    assert values["POSTGRES_PASSWORD"] != values["DATABASE_PASSWORD"]
    assert values["MINIO_ROOT_PASSWORD"] != values["MINIO_APP_SECRET_KEY"]
```

补充已有文件缺字段、宽权限、软链接、目录误用、两次并发生成和生成失败不得留下半个文件。已有不完整文件应报错，不能重建秘密。
Run: `python3 -m pytest tests/test_langfuse_secrets.py -v`，Expected: 文件不存在。

- [ ] **Step 2: 实现明确的密钥 schema。**

生成器导出 `ensure_secrets(path: Path) -> None`，使用 `secrets` 模块：

```python
import secrets
import uuid

def new_values():
    token = lambda: secrets.token_hex(32)
    return {
        "POSTGRES_USER": "langfuse_admin",
        "POSTGRES_PASSWORD": token(),
        "POSTGRES_DB": "postgres",
        "DATABASE_USER": "langfuse",
        "DATABASE_NAME": "langfuse",
        "DATABASE_PASSWORD": token(),
        "REDIS_PASSWORD": token(),
        "CLICKHOUSE_ADMIN_PASSWORD": token(),
        "CLICKHOUSE_USER": "langfuse",
        "CLICKHOUSE_PASSWORD": token(),
        "CLICKHOUSE_DATABASE": "langfuse",
        "MINIO_ROOT_USER": "lfroot" + secrets.token_hex(8),
        "MINIO_ROOT_PASSWORD": token(),
        "MINIO_APP_ACCESS_KEY": "lfapp" + secrets.token_hex(8),
        "MINIO_APP_SECRET_KEY": token(),
        "NEXTAUTH_SECRET": token(),
        "SALT": token(),
        "ENCRYPTION_KEY": token(),
        "LANGFUSE_INIT_ORG_ID": str(uuid.uuid4()),
        "LANGFUSE_INIT_PROJECT_ID": str(uuid.uuid4()),
        "LANGFUSE_INIT_USER_EMAIL": "admin-" + secrets.token_hex(6) + "@example.invalid",
        "LANGFUSE_INIT_USER_PASSWORD": token(),
        "LANGFUSE_INIT_PROJECT_PUBLIC_KEY": "pk-lf-" + str(uuid.uuid4()),
        "LANGFUSE_INIT_PROJECT_SECRET_KEY": "sk-lf-" + token(),
    }
```

管理员地址是不可投递的随机初始标识，不是实际环境域名或真实用户邮箱；操作者登录后可改。所有密码为十六进制，避免 shell/env、SQL 和连接串转义问题。

`ensure_secrets` 使用目标目录中的 `os.open(..., O_CREAT|O_EXCL|O_NOFOLLOW, 0o600)` 临时文件，写入并 `fsync`，通过 `os.link(temp_path, path)` 的独占创建发布最终文件；目标已存在则校验权限和全部 schema 后复用。删除自己的临时文件，禁止覆盖最终文件。对父目录软链接和现有目标软链接明确失败。CLI 接收唯一绝对文件路径，成功不输出，失败只输出结构化错误代码。

- [ ] **Step 3: 在目标执行生成器。**

```yaml
- name: Create private runtime configuration directory
  ansible.builtin.file:
    path: "{{ langfuse_home }}"
    state: directory
    owner: root
    group: root
    mode: "0700"

- name: Install target-side secret generator
  ansible.builtin.copy:
    src: files/generate_secrets.py
    dest: "{{ langfuse_home }}/generate_secrets.py"
    owner: root
    group: root
    mode: "0700"

- name: Generate secrets only on first deployment
  ansible.builtin.command:
    argv:
      - python3
      - "{{ langfuse_home }}/generate_secrets.py"
      - "{{ langfuse_home }}/secrets.env"
    creates: "{{ langfuse_home }}/secrets.env"
  no_log: true
```

随后始终执行生成器的 `--validate` 模式，验证已有文件而不改值。秘密读取、渲染、初始化、认证 HTTP 请求和包含秘密的失败结果都加 `no_log: true`；不要 `slurp` 密钥回控制端。原生服务用独立服务用户，因此它们所需的配置目录放在 `base_deploy_dir` 下专用版本目录，权限允许该服务用户读取；不让非 root 服务穿越 `langfuse_home`。

- [ ] **Step 4: 运行密钥测试并更新知识卡。**

Run: `python3 -m pytest tests/test_langfuse_secrets.py -v`，Expected: PASS。
完整回归和发布门禁通过后，授权提交点：
`feat: generate persistent private runtime secrets`。

## Task 5: 安装本地制品、目录与独立 systemd 生命周期

**Files:**
- Modify: `modules/langfuse/install_runtime.yaml`
- Modify: `modules/langfuse/vars.yaml`
- Create: `modules/langfuse/template/container-start.sh.j2`
- Create: `modules/langfuse/template/container.service.j2`
- Create: `modules/langfuse/template/native.service.j2`
- Create: `modules/langfuse/tasks/handlers.yaml`
- Create: `tests/test_langfuse_templates.py`

- [ ] **Step 1: 定义渲染 fixture 与生命周期合约。**

fixture 使用 `jinja2.Environment(undefined=StrictUndefined)`，注册与 Ansible 模板使用一致的过滤器；`render(name, **values)` 只从 `modules/langfuse/template/` 加载。代表性测试：

```python
def test_container_runs_in_foreground_without_pull(render):
    script = render(
        "container-start.sh.j2",
        container_name="langfuse-web",
        docker_bin="/usr/bin/docker",
        container_args=["--network", "host", "--env-file", "/opt/infra/langfuse/web.env"],
        image_id="sha256:" + "a" * 64,
        command_args=[],
    )
    assert "exec /usr/bin/docker run" in script
    assert "--pull=never" in script
    assert "--detach" not in script
    assert "docker compose" not in script
    assert "--restart=" not in script

def test_dependency_restart_relationships(render):
    unit = render(
        "container.service.j2",
        service_name="Langfuse Web", container_name="langfuse-web",
        start_script="/opt/infra/langfuse/web-start.sh",
        docker_bin="/usr/bin/docker",
        dependencies=[
            "langfuse-postgresql.service", "langfuse-redis.service",
            "langfuse-clickhouse.service", "langfuse-minio.service",
        ],
        readiness_name="application-dependencies",
        runtime_home="/opt/infra/langfuse",
    )
    assert "PartOf=langfuse-postgresql.service" in unit
    assert "After=docker.service" in unit
    assert "ExecStartPre=" in unit
    assert "Restart=on-failure" in unit
```

Run: `python3 -m pytest tests/test_langfuse_templates.py -v`，Expected: 模板缺失。

- [ ] **Step 2: 安装目录、原生版本和镜像。**

创建 `langfuse-redis`、`langfuse-clickhouse` 两个 system 用户，无登录 shell。目录分工固定：

```text
base_deploy_dir/langfuse/                       root:root 0700，容器配置/脚本/秘密
base_deploy_dir/langfuse-redis-7.2.6/           root:root 0755，二进制
base_deploy_dir/langfuse-redis/                稳定软链接，指向版本目录
base_deploy_dir/langfuse-clickhouse-25.3.6.56/  root:root 0755，二进制
base_deploy_dir/langfuse-clickhouse/           稳定软链接，指向版本目录
base_deploy_dir/langfuse-redis-config/         root:langfuse-redis 0750
base_deploy_dir/langfuse-clickhouse-config/    root:langfuse-clickhouse 0750
data_dirs[0]/langfuse/postgresql/              镜像已核对的 PostgreSQL uid/gid
data_dirs[0]/langfuse/redis/                   langfuse-redis
data_dirs[0]/langfuse/clickhouse/              langfuse-clickhouse
data_dirs[0]/langfuse/minio/                   镜像已核对的 MinIO uid/gid
data_dirs[0]/langfuse/caddy/{data,config}/     root:root，保存 ACME 状态
base_log_dir/langfuse/{redis,clickhouse}/      对应原生服务用户
```

目标归档缓存放 `{{ base_tmp_dir }}/langfuse-artifacts/`，控制端 `copy` 后目标再次 `stat` 校验 SHA-256。先检查 tar 路径，再 `unarchive` 原生制品；从完整版本目录切换稳定软链接，不擦除旧版本。

容器归档使用 `docker image load --input` 读取解压后的 tar。每次安装先 `docker image inspect <image_id>`，缺失才加载；加载后核对 image ID、平台和版本标签均符合制品声明。镜像内用户和 binary probe 的结果进入验收，不仅看 `docker load` 返回码。

- [ ] **Step 3: 编写前台容器启动脚本。**

模板将参数逐项 shell quote；使用 Ansible 已有 `quote` 过滤器，测试 fixture 注册 `env.filters["quote"] = shlex.quote`，覆盖路径空格。脚本内容：

```bash
#!/usr/bin/env bash
set -euo pipefail
exec {{ docker_bin }} run --rm --pull=never \
  --name {{ container_name }} \
{% for arg in container_args %}
  {{ arg | quote }} \
{% endfor %}
  {{ image_id }}{% for arg in command_args %} {{ arg | quote }}{% endfor %}
```

五个服务都使用 `--network host`，避免混合本地服务的容器桥接寻址问题。PostgreSQL 增加命令 `postgres -c listen_addresses=0.0.0.0 -p <postgres_port>`；MinIO `server --address 0.0.0.0:<api> --console-address 0.0.0.0:<console> /data`；Web/Worker 通过各自 env 中 `HOSTNAME=0.0.0.0` 和 `PORT` 控制监听。

挂载均使用绝对路径。五项 `container_args` 都包含
`["--log-driver", "local", "--log-opt", "max-size=10m", "--log-opt", "max-file=3"]`。
容器标准输出由 Docker `local` logging driver 限额保存，同时 systemd 收集前台 CLI 输出；知识卡写清 `journalctl -u` 和 `docker logs` 的用途。不把数据库的数据目录当成日志目录。

- [ ] **Step 4: 编写容器 unit 与原生 unit。**

`container.service.j2` 的核心：

```ini
[Unit]
Description={{ service_name }}
Wants=docker.service{% for dep in dependencies %} {{ dep }}{% endfor %}
After=docker.service network-online.target{% for dep in dependencies %} {{ dep }}{% endfor %}
{% if dependencies %}
PartOf={{ dependencies | join(' ') }}
{% endif %}

[Service]
Type=simple
User=root
ExecStartPre=-{{ docker_bin }} rm -f {{ container_name }}
ExecStartPre=/usr/bin/python3 {{ runtime_home }}/runtime.py wait {{ readiness_name }}
ExecStart={{ start_script }}
ExecStop={{ docker_bin }} stop --time 30 {{ container_name }}
Restart=on-failure
RestartSec=5
TimeoutStartSec=360
TimeoutStopSec=45
LimitNOFILE=65535
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

`rm -f` 仅用于本模块拥有的固定名称容器，不能删除其他容器。数据服务的 `readiness_name=none` 返回成功；Web/Worker 等待四项依赖；Caddy 等待 Web。`native.service.j2` 用对应 `User`/`Group`、`ExecStart` 直接启动二进制，保留 `Restart=on-failure`、日志、文件数和 stop timeout，不使用 Docker。

`native.service.j2` 内容：

```ini
[Unit]
Description={{ service_name }}
After=network-online.target

[Service]
Type=simple
User={{ service_user }}
Group={{ service_user }}
ExecStart={{ native_executable }} {{ native_arguments }}
Restart=on-failure
RestartSec=5
TimeoutStartSec=300
TimeoutStopSec=45
LimitNOFILE=65535
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
```

Redis 的 `native_executable` 是稳定 home 下 `redis-server`，
`native_arguments` 是专用 `redis.conf` 的绝对路径。ClickHouse 是稳定 home 下
`clickhouse`，参数由 `server` 和专用配置路径组成。root 管理路径不得含换行或
systemd 控制字符，渲染时正确引用含空格路径。

单元写入 `/etc/systemd/system/`。原生目录配置文件 `0640`，服务用户可读；容器 env/秘密 `0600`，root 可读。

- [ ] **Step 5: 明确配置变更的重启传播。**

`handlers.yaml` 为每个 unit 定义独立 `ansible.builtin.systemd_service` handler。配置文件变化仅 notify 对应服务；unit 或 start script 变化需要 daemon-reload 并重启对应服务。依赖关系为：

```text
PostgreSQL ─┐
Redis ─────┤→ Web → Caddy
ClickHouse ┤→ Worker
MinIO ─────┘
```

Web/Worker 的 `PartOf` 是四个数据服务，Caddy 的 `PartOf` 是 Web。显式重启数据服务会传播到应用并执行健康等待；Worker 变更不会重启 Web/Caddy。不用 `BindsTo` 将暂时的依赖故障变成消费者永久停止；数据服务自身重启后，应用通过自身连接重试恢复，后检验证恢复结果。依赖重启顺序通过 `After` 和 `ExecStartPre wait` 保证。

首次安装的模板变更不应在初始化前提前启动应用。每个 play 单独注册自己的 handler：
数据服务的 handler 只在数据服务阶段 flush；Web/Worker 的 env/unit/template 放到
`start_langfuse.yaml` 阶段处理；Caddy 放到 `start_caddy.yaml` 阶段处理。
不能在 `install_runtime.yaml` 结尾触发所有应用 restart；首次写入 unit 只 daemon-reload。
`tasks/handlers.yaml` 使用不同 `listen` 名称区分服务，避免同名 handler 遮蔽。
二次部署必须确认模板未变时无 restart。

- [ ] **Step 6: 验证 shell、unit 和资产释放边界。**

Run: `python3 -m pytest tests/test_langfuse_templates.py -v`。
测试将渲染脚本写入临时目录，执行 `bash -n`；unit 用断言检查依赖顺序、私有权限、前台命令。Linux 静态验证环境补充 `systemd-analyze verify`，缺少 Docker/unit executable 时区分依赖环境错误，不把它当成部署成功。
知识卡更新目录归属、生命周期、失败恢复。
完整回归后的授权提交点：
`feat: install independent offline runtime services`。

## Task 6: Redis、ClickHouse 配置及四项数据服务健康

**Files:**
- Create: `modules/langfuse/template/redis.conf.j2`
- Create: `modules/langfuse/template/clickhouse-config.xml.j2`
- Create: `modules/langfuse/template/clickhouse-users.xml.j2`
- Create: `modules/langfuse/files/runtime.py`
- Create: `modules/langfuse/start_dependencies.yaml`
- Create: `tests/test_langfuse_runtime.py`
- Modify: `tests/test_langfuse_templates.py`

- [ ] **Step 1: 添加原生配置与健康门禁红灯测试。**

```python
import xml.etree.ElementTree as ET

def test_redis_persistence_auth_and_binding(render):
    text = render(
        "redis.conf.j2", redis_port=6380,
        redis_data_dir="/data/langfuse/redis",
        redis_log_dir="/opt/infra/log/langfuse/redis",
        redis_password="test-only-password",
    )
    for expected in (
        "bind 0.0.0.0", "port 6380", "appendonly yes",
        "maxmemory-policy noeviction", "requirepass test-only-password",
        "daemonize no",
    ):
        assert expected in text

def test_clickhouse_is_single_node_with_query_log(render):
    text = render(
        "clickhouse-config.xml.j2",
        clickhouse_http_port=8123, clickhouse_native_port=19000,
        clickhouse_data_dir="/data/langfuse/clickhouse",
        clickhouse_log_dir="/opt/infra/log/langfuse/clickhouse",
        clickhouse_users_file="/opt/infra/langfuse-clickhouse-config/users.xml",
    )
    root = ET.fromstring(text)
    assert root.findtext("listen_host") == "0.0.0.0"
    assert root.findtext("tcp_port") == "19000"
    assert root.findtext("query_log/table") == "query_log"
    assert root.find("remote_servers") is None
```

`tests/test_langfuse_runtime.py` 用假 socket、HTTP 和 subprocess 测试 `probe(service, config, secrets)`：端口开但协议异常失败；Redis 错误密码失败；ClickHouse `SELECT 1` 不等于 1 失败；依赖缺失时 Web 健康等待不成功；超时返回固定错误代码且 stderr 不含秘密。

Run 对应两个测试文件，Expected: 缺失实现导致失败。

- [ ] **Step 2: 实现 Redis 配置。**

```text
bind 0.0.0.0
port {{ redis_port }}
protected-mode yes
daemonize no
dir {{ redis_data_dir }}
appendonly yes
appendfsync everysec
maxmemory-policy noeviction
requirepass {{ redis_password }}
logfile {{ redis_log_dir }}/redis.log
```

目标 `runtime.py render-env` 同时读取秘密并在目标渲染所需密码配置；
控制端 Jinja 只处理非秘密骨架，不读取 `secrets.env`。控制端给 `redis_password`
传入固定内部 token `__TARGET_REDIS_PASSWORD__`，目标标准库 helper 使用
`skeleton.replace("__TARGET_REDIS_PASSWORD__", secret["REDIS_PASSWORD"])` 完成替换，
并确认没有残留 token 后原子写入最终 `redis.conf`，权限 `0640`。
token 是内部秘密注入协议，不是允许省略配置或校验和。
文件变化状态只返回 `changed=true/false`，目标不安装 Jinja2。

- [ ] **Step 3: 实现 ClickHouse 单机配置。**

```xml
<clickhouse>
  <listen_host>0.0.0.0</listen_host>
  <http_port>{{ clickhouse_http_port }}</http_port>
  <tcp_port>{{ clickhouse_native_port }}</tcp_port>
  <path>{{ clickhouse_data_dir }}/</path>
  <tmp_path>{{ clickhouse_data_dir }}/tmp/</tmp_path>
  <user_files_path>{{ clickhouse_data_dir }}/user_files/</user_files_path>
  <users_config>{{ clickhouse_users_file }}</users_config>
  <logger>
    <level>information</level>
    <log>{{ clickhouse_log_dir }}/clickhouse.log</log>
    <errorlog>{{ clickhouse_log_dir }}/clickhouse-error.log</errorlog>
    <size>100M</size><count>5</count>
  </logger>
  <query_log>
    <database>system</database><table>query_log</table>
    <flush_interval_milliseconds>7500</flush_interval_milliseconds>
    <engine>ENGINE = MergeTree PARTITION BY toYYYYMM(event_date)
      ORDER BY (event_date, event_time) TTL event_date + INTERVAL 30 DAY</engine>
  </query_log>
</clickhouse>
```

`clickhouse-users.xml.j2` 内容：

```xml
<clickhouse>
  <profiles><default><log_queries>1</log_queries></default></profiles>
  <users>
    <default>
      <password_sha256_hex>{{ clickhouse_admin_password_sha256 }}</password_sha256_hex>
      <networks><ip>127.0.0.1</ip></networks>
      <profile>default</profile><quota>default</quota>
      <access_management>1</access_management>
    </default>
    <langfuse>
      <password_sha256_hex>{{ clickhouse_password_sha256 }}</password_sha256_hex>
      <networks><ip>0.0.0.0/0</ip></networks>
      <profile>default</profile><quota>default</quota>
    </langfuse>
  </users>
  <quotas>
    <default>
      <interval><duration>3600</duration><queries>0</queries><errors>0</errors>
        <result_rows>0</result_rows><read_rows>0</read_rows><execution_time>0</execution_time>
      </interval>
    </default>
  </quotas>
</clickhouse>
```

两个密码哈希在控制端骨架中使用固定 token，在目标用
`hashlib.sha256(password.encode()).hexdigest()` 替换，不回传控制端。
Langfuse 用户需要创建/迁移/查询 `langfuse` 数据库的权限。
不要同时在 XML 和 SQL 中重复创建同名用户；用户通过 XML 持续声明，
数据库通过一次性初始化创建。

确认所选 static binary 所需的默认配置节点足够；在隔离 Linux 运行实际 `clickhouse server --config-file`，执行认证查询、`SYSTEM FLUSH LOGS` 和 `SELECT count() FROM system.query_log`。没有 query_log 不算通过。

- [ ] **Step 4: 实现目标端标准库健康 CLI。**

`runtime.py` 提供接口：

```text
runtime.py wait none|postgresql|redis|clickhouse|minio|dependencies|application-dependencies|web|worker
runtime.py probe all
runtime.py render-env
runtime.py initialize postgresql|clickhouse|minio
```

CLI 默认配置根由脚本自身所在目录确定。`load_env(path)` 仅解析 `KEY=VALUE`，禁止 `eval`/执行 shell。HTTP 用 `urllib.request`，Redis 用 RESP socket：

```python
def resp_command(parts):
    chunks = [f"*{len(parts)}\r\n".encode()]
    for value in parts:
        data = value.encode()
        chunks.extend([f"${len(data)}\r\n".encode(), data, b"\r\n"])
    return b"".join(chunks)

def probe_redis(host, port, password):
    import socket
    with socket.create_connection((host, port), timeout=5) as connection:
        connection.sendall(resp_command(["AUTH", password]))
        if connection.recv(1024) != b"+OK\r\n":
            raise RuntimeError("redis_auth_failed")
        connection.sendall(resp_command(["PING"]))
        if connection.recv(1024) != b"+PONG\r\n":
            raise RuntimeError("redis_ping_failed")
```

固定探测合约：

| 服务 | 成功条件 |
| --- | --- |
| PostgreSQL | `docker exec langfuse-postgresql pg_isready -U langfuse_admin -p <port>` 成功；初始化后再以应用账户执行 `SELECT 1` |
| Redis | AUTH 成功且 PING 返回 PONG |
| ClickHouse | HTTP 认证查询 `SELECT 1` 返回 `1`，本地 native client 认证查询也成功 |
| MinIO | `/minio/health/ready` 返回 200；初始化后 mc 使用应用凭据读取 bucket |
| Web | `/api/public/ready` 返回 200 |
| Worker | `/api/ready` 和 `/api/health` 返回 200，不只验证端口 |

`wait dependencies` 只等待四项依赖协议，用于首次初始化前；
`wait application-dependencies` 在此基础上核验三个初始化标记与实际对象/凭据，
用于 Web/Worker unit 的 `ExecStartPre`。标记缺失不得启动应用。

`wait` 总超时 300 秒，单次请求 5 秒，重试间隔 2 秒；用 `time.monotonic()` 截止时间。程序内部有界重试属于运行时功能，不在 Agent 会话中 sleep 轮询。stderr 只输出 `{"ok":false,"service":"redis","error":"redis_ping_failed"}` 这类固定错误码，不能输出带认证 URL、请求头、SQL 或秘密的原始异常。

- [ ] **Step 5: 按顺序启动依赖并等待就绪。**

```yaml
- name: Start independent data services
  ansible.builtin.systemd_service:
    name: "{{ item }}"
    enabled: true
    state: started
    daemon_reload: true
  loop:
    - langfuse-postgresql.service
    - langfuse-redis.service
    - langfuse-clickhouse.service
    - langfuse-minio.service

- name: Wait for all dependency protocols
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", wait, dependencies]
  changed_when: false
  no_log: true
```

依赖启动前完成配置生成和各自目录权限。初始化服务未运行时，不允许启动 Web/Worker。

- [ ] **Step 6: 绿灯和隔离协议验证。**

Run: `python3 -m pytest tests/test_langfuse_runtime.py tests/test_langfuse_templates.py -v`。
在可丢弃 Linux 环境使用实际二进制验证 Redis/ClickHouse 配置解析与认证。该环境由执行者自己创建时不触及 `single-x86`；没有可用隔离 Linux 则明确记录该项未执行，不把静态测试等同于实际服务验收。
更新知识卡，完整回归后的授权提交点：
`feat: start authenticated runtime dependencies`。

## Task 7: 幂等初始化 PostgreSQL、ClickHouse 和 MinIO

**Files:**
- Create: `modules/langfuse/initialize.yaml`
- Create: `modules/langfuse/files/minio-init.sh`
- Modify: `modules/langfuse/files/runtime.py`
- Modify: `tests/test_langfuse_runtime.py`

- [ ] **Step 1: 用假服务记录初始化操作并验证重试。**

增加测试：已有数据库/role/bucket/user 不重建；首次成功才写标记；PostgreSQL 成功但 MinIO 失败时第二次仅补齐未完成部分；标记存在但数据丢失或凭据不匹配时失败，不跳过健康验证。测试通过注入 `run_command`/`http_request`，不连接真实数据库。

```python
def test_failed_initialization_does_not_mark_success(tmp_path, runtime_module, monkeypatch):
    def fail_operation(*args, **kwargs):
        raise RuntimeError("minio_initialization_failed")
    monkeypatch.setattr(runtime_module, "initialize_minio", fail_operation)
    marker = tmp_path / "minio.initialized"
    import pytest
    with pytest.raises(RuntimeError, match="minio"):
        runtime_module.initialize_once("minio", marker, {}, {})
    assert not marker.exists()
```

实现接口 `initialize_once(service, marker: Path, config: dict, secrets: dict) -> bool`，返回是否新初始化。Run 对应测试，Expected: 新增接口缺失。

- [ ] **Step 2: PostgreSQL 通过已加载镜像内 psql 初始化。**

`runtime.py` 从秘密组装 SQL，通过 subprocess stdin 传给 `docker exec -i`，命令行只出现用户名/端口/数据库，不包含密码。连接使用容器内 Unix socket管理用户；若所选镜像需要密码，使用容器内已有 `POSTGRES_PASSWORD`，不在 Docker 参数中传入实际值。

```sql
SELECT 'CREATE ROLE langfuse LOGIN PASSWORD ' ||
       quote_literal(:'app_password')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'langfuse')
\gexec
SELECT 'CREATE DATABASE langfuse OWNER langfuse'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'langfuse')
\gexec
```

`psql -v ON_ERROR_STOP=1`，`app_password` 用 stdin 的 `\set` 设置；密码生成器保证十六进制，不直接拼接操作者自由 SQL。初始化后用应用凭据查询 `SELECT 1`，验证 owner/role 正确。已有 role 不执行 `ALTER PASSWORD`，秘密轮换不属于重入部署。

- [ ] **Step 3: ClickHouse 初始化数据库与日志验证。**

用户由 `users.xml` 创建。通过认证 HTTP/native client 执行：

```sql
CREATE DATABASE IF NOT EXISTS langfuse;
SELECT 1;
SYSTEM FLUSH LOGS;
SELECT count() FROM system.query_log;
```

禁止 `ON CLUSTER`、Keeper、ZooKeeper、replicated engine 或外部集群依赖。Langfuse 表和 schema migration 由固定 Web 镜像执行，不手写其应用表结构。

- [ ] **Step 4: MinIO 使用同一已加载镜像中的 mc 初始化。**

`minio-init.sh` 在临时容器内运行，挂载只读 `secrets.env` 和脚本，`--network host --pull=never --rm`，不额外增加 mc 下载物料。容器内用 shell 读取生成器保证安全的 env 文件，设置临时 mc config：

```bash
#!/bin/sh
set -eu
set +x
. /run/langfuse/secrets.env
mc --config-dir /tmp/mc alias set lf "$MINIO_ENDPOINT" "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" >/dev/null
mc --config-dir /tmp/mc mb --ignore-existing lf/langfuse >/dev/null
if ! mc --config-dir /tmp/mc admin user info lf "$MINIO_APP_ACCESS_KEY" >/dev/null 2>&1; then
  mc --config-dir /tmp/mc admin user add lf "$MINIO_APP_ACCESS_KEY" "$MINIO_APP_SECRET_KEY" >/dev/null
fi
mc --config-dir /tmp/mc admin policy create lf langfuse-events /run/langfuse/policy.json >/dev/null
mc --config-dir /tmp/mc admin policy attach lf langfuse-events --user "$MINIO_APP_ACCESS_KEY" >/dev/null
mc --config-dir /tmp/mc alias set app "$MINIO_ENDPOINT" "$MINIO_APP_ACCESS_KEY" "$MINIO_APP_SECRET_KEY" >/dev/null
mc --config-dir /tmp/mc stat app/langfuse >/dev/null
```

`MINIO_ENDPOINT` 是临时容器的非秘密 env，指向本机配置的 API 端口。临时容器文件系统中写 mc config，退出即删除，不在宿主 root home 保存 credentials。

policy 固定为该 bucket 的 List/Get/Put/Delete，示例代码：

```python
policy = {
    "Version": "2012-10-17",
    "Statement": [
        {"Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
         "Resource": ["arn:aws:s3:::langfuse"]},
        {"Effect": "Allow",
         "Action": ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"],
         "Resource": ["arn:aws:s3:::langfuse/*"]},
    ],
}
```

检查应用用户已存在时凭据有效，不能仅凭 user info 跳过验证。`mc` 输出和错误由 `no_log` 覆盖，helper 只返回固定错误码。

- [ ] **Step 5: 每项初始化成功后写入独立标记。**

标记存 `{{ langfuse_home }}/state/`，如 `postgresql.initialized`、`clickhouse.initialized`、`minio.initialized`，内容是版本/schema 标识，不含秘密。采用临时文件和原子 rename；写之前验证初始化对象存在且应用凭据有效。

```yaml
- name: Initialize each healthy dependency
  ansible.builtin.command:
    argv:
      - python3
      - "{{ langfuse_home }}/runtime.py"
      - initialize
      - "{{ item }}"
  loop: [postgresql, clickhouse, minio]
  register: langfuse_initialization
  changed_when: "'\"changed\": true' in langfuse_initialization.stdout"
  no_log: true
```

Redis 通过首次启动的持久配置初始化，不创建虚假的数据库 marker。后续执行仍验证四个协议和初始化对象，不重复生成服务身份。

- [ ] **Step 6: 绿灯、初始化中断与恢复验证。**

Run: `python3 -m pytest tests/test_langfuse_runtime.py -v`。
隔离环境模拟 MinIO 初始化失败、恢复后重复执行；数据库和对象数据仍存在，标记只在完整成功后出现。
知识卡更新初始化/恢复流程，完整回归后的授权提交点：
`feat: initialize persistent Langfuse data services`。

## Task 8: 生成连接配置，启动 Langfuse Web 和 Worker

**Files:**
- Create: `modules/langfuse/template/runtime.env.j2`
- Create: `modules/langfuse/start_langfuse.yaml`
- Modify: `modules/langfuse/files/runtime.py`
- Modify: `tests/test_langfuse_runtime.py`
- Modify: `tests/test_langfuse_templates.py`

- [ ] **Step 1: 添加连接配置和启动门禁测试。**

测试 `build_app_env(config, secrets, service)` 在 HTTP 模式生成 `NEXTAUTH_URL=http://<domain>:<http_port>`，HTTPS 模式生成 `https://<domain>:<https_port>`，标准端口可以省略。检查 Web/Worker 的端口不同、数据库和 S3 使用配置端口、秘密没有进入 `runtime.env`；四项依赖失败或初始化未完成时应用不得启动。

```python
def test_app_environment_uses_single_node_endpoints(runtime_module, secret_values):
    config = {
        "domain": "runtime.example.test", "tls_enabled": False,
        "http_port": 8080, "https_port": 8443, "web_port": 3100,
        "worker_port": 3130, "postgres_port": 5433, "redis_port": 6381,
        "clickhouse_http_port": 8124, "clickhouse_native_port": 19001,
        "minio_api_port": 9100,
    }
    values = runtime_module.build_app_env(config, secret_values, "web")
    assert values["NEXTAUTH_URL"] == "http://runtime.example.test:8080"
    assert values["CLICKHOUSE_CLUSTER_ENABLED"] == "false"
    assert values["REDIS_PORT"] == "6381"
    assert values["PORT"] == "3100"
    assert values["HOSTNAME"] == "0.0.0.0"
    assert values["TELEMETRY_ENABLED"] == "false"
```

`secret_values` 是测试 fixture，调用路径加载的生成器 `new_values()`，
不导出测试工具到生产 `runtime.py`。Run 两个测试文件，Expected: 缺少环境构造接口。

- [ ] **Step 2: 在目标构造完整应用环境。**

`runtime.env.j2` 只含非秘密 domain/TLS/端口配置，字段采用
`LANGFUSE_DOMAIN`、`LANGFUSE_TLS_ENABLED`、`LANGFUSE_HTTP_PORT` 等
`LANGFUSE_<配置字段大写>` 形式；目标 helper 显式映射回小写 config，并将端口转成 int、
TLS 转成严格 boolean。`runtime.py render-env` 读取它和目标 `secrets.env`，
生成 root `0600` 的 `web.env`、`worker.env`、`postgresql.env`、`minio.env`，
以及原生服务密码配置。内容变化才原子更新。

`build_app_env` 的字段必须完整：

```python
from urllib.parse import quote

values = {
    "HOSTNAME": "0.0.0.0",
    "PORT": str(config["web_port"] if service == "web" else config["worker_port"]),
    "NEXTAUTH_URL": public_url(config),
    "DATABASE_URL": (
        "postgresql://" + quote(secret["DATABASE_USER"], safe="") + ":"
        + quote(secret["DATABASE_PASSWORD"], safe="")
        + "@127.0.0.1:" + str(config["postgres_port"]) + "/langfuse"
    ),
    "SALT": secret["SALT"],
    "ENCRYPTION_KEY": secret["ENCRYPTION_KEY"],
    "CLICKHOUSE_URL": f"http://127.0.0.1:{config['clickhouse_http_port']}",
    "CLICKHOUSE_MIGRATION_URL": f"clickhouse://127.0.0.1:{config['clickhouse_native_port']}",
    "CLICKHOUSE_DB": "langfuse",
    "CLICKHOUSE_USER": secret["CLICKHOUSE_USER"],
    "CLICKHOUSE_PASSWORD": secret["CLICKHOUSE_PASSWORD"],
    "CLICKHOUSE_CLUSTER_ENABLED": "false",
    "REDIS_HOST": "127.0.0.1",
    "REDIS_PORT": str(config["redis_port"]),
    "REDIS_AUTH": secret["REDIS_PASSWORD"],
    "REDIS_TLS_ENABLED": "false",
    "LANGFUSE_S3_EVENT_UPLOAD_BUCKET": "langfuse",
    "LANGFUSE_S3_EVENT_UPLOAD_REGION": "us-east-1",
    "LANGFUSE_S3_EVENT_UPLOAD_ACCESS_KEY_ID": secret["MINIO_APP_ACCESS_KEY"],
    "LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY": secret["MINIO_APP_SECRET_KEY"],
    "LANGFUSE_S3_EVENT_UPLOAD_ENDPOINT": f"http://127.0.0.1:{config['minio_api_port']}",
    "LANGFUSE_S3_EVENT_UPLOAD_FORCE_PATH_STYLE": "true",
    "LANGFUSE_S3_EVENT_UPLOAD_PREFIX": "events/",
    "LANGFUSE_S3_BATCH_EXPORT_ENABLED": "false",
    "TELEMETRY_ENABLED": "false",
}
if service == "web":
    values["NEXTAUTH_SECRET"] = secret["NEXTAUTH_SECRET"]
    values.update({key: value for key, value in secret.items()
                   if key.startswith("LANGFUSE_INIT_")})
    values["LANGFUSE_INIT_ORG_NAME"] = "InfraAI"
    values["LANGFUSE_INIT_PROJECT_NAME"] = "Runtime Acceptance"
    values["LANGFUSE_INIT_USER_NAME"] = "Runtime Administrator"
```

`public_url(config)` 是同文件定义的纯函数，按 TLS 模式和标准端口生成浏览器/API URL。127.0.0.1 是同一主机内部连接地址，服务监听仍为 `0.0.0.0`。

本期不提供浏览器附件直传或批量导出；如固定版本 env schema 强制要求 media/export 字段，明确关闭对应功能或配置同 bucket，并避免给浏览器返回本机回环 URL。通过所选镜像启动校验 env schema，不能只用字符串断言。

- [ ] **Step 3: 启动 Web，确认迁移后再启动 Worker。**

```yaml
- name: Ensure dependencies and initialization are healthy
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", wait, application-dependencies]
  changed_when: false
  no_log: true
- name: Start Langfuse Web with fixed offline image
  ansible.builtin.systemd_service:
    name: langfuse-web.service
    state: started
    enabled: true
- name: Wait for Langfuse Web readiness
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", wait, web]
  changed_when: false
  no_log: true
- name: Start Langfuse Worker after Web migrations
  ansible.builtin.systemd_service:
    name: langfuse-worker.service
    state: started
    enabled: true
- name: Wait for Langfuse Worker readiness
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", wait, worker]
  changed_when: false
  no_log: true
```

Worker v3.106.0 健康/就绪路由已核对为 `/api/health`、`/api/ready`；使用配置的 `worker_port`。
Web `/api/public/ready` 主要判断进程是否可接流量，不证明四项数据服务健康，所以必须同时保留依赖探测、Web health 和任务 10 的真实 trace 回查。管理员/API Key 由上游 `LANGFUSE_INIT_*` 创建，复用持久 secrets，不通过控制端 API 打印密钥。

- [ ] **Step 4: 验证环境、版本和迁移失败处理。**

Run: `python3 -m pytest tests/test_langfuse_runtime.py tests/test_langfuse_templates.py -v`。
隔离环境确认 Web/Worker 使用 3.106.0 镜像并完成迁移；故意设置错误 ClickHouse 凭据应在等待/后检失败，不能继续把 Caddy 入口标成部署成功。更新知识卡。
完整回归后的授权提交点：`feat: run offline Langfuse web and worker`。

## Task 9: 默认 HTTP 入口与显式 ACME HTTPS

**Files:**
- Create: `modules/langfuse/template/Caddyfile.j2`
- Create: `modules/langfuse/start_caddy.yaml`
- Modify: `modules/langfuse/files/runtime.py`
- Modify: `tests/test_langfuse_templates.py`
- Modify: `tests/test_langfuse_runtime.py`

- [ ] **Step 1: 编写 HTTP/TLS 分支测试。**

```python
def test_http_mode_never_enables_implicit_tls(render):
    text = render(
        "Caddyfile.j2", domain="runtime.example.test", tls_enabled=False,
        http_port=8080, https_port=8443, web_port=3100,
    )
    assert "auto_https off" in text
    assert "http://runtime.example.test:8080" in text
    assert "reverse_proxy 127.0.0.1:3100" in text
    assert "tls internal" not in text

def test_https_mode_uses_acme_and_configured_ports(render):
    text = render(
        "Caddyfile.j2", domain="runtime.example.test", tls_enabled=True,
        http_port=8080, https_port=8443, web_port=3100,
    )
    assert "http_port 8080" in text
    assert "https_port 8443" in text
    assert "https://runtime.example.test:8443" in text
    assert "auto_https off" not in text
    assert "tls internal" not in text
```

补充 TLS 握手错误、证书域名不匹配、DNS 失败、HTTP 重定向地址错误时检查失败；不能通过跳过证书验证使测试变绿。Run 对应测试，Expected: 模板缺失。

- [ ] **Step 2: 实现 Caddyfile。**

```caddyfile
{
    admin off
    http_port {{ http_port }}
    https_port {{ https_port }}
{% if not tls_enabled %}
    auto_https off
{% endif %}
}
{% if tls_enabled %}
https://{{ domain }}:{{ https_port }} {
{% else %}
http://{{ domain }}:{{ http_port }} {
{% endif %}
    bind 0.0.0.0
    reverse_proxy 127.0.0.1:{{ web_port }}
    log {
        output stdout
        format json
    }
}
```

ACME 需要公共 DNS 和验证流量可达；即使业务使用非标准 HTTP/HTTPS 端口，ACME 验证通常仍要求公网 80/443 映射到配置监听器。知识卡明确这一条件，不自动创建防火墙/NAT/DNS 配置。TLS 模式不配置 `tls internal` 或失败回退 HTTP。

- [ ] **Step 3: 用已加载镜像验证配置，再启动入口。**

执行 `docker run --rm --pull=never --network host`，挂载 Caddyfile，运行 `caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile`。验证通过后 `systemd_service state=started enabled=true`。容器挂载 Caddy data/config 持久目录，重启或重入不得删除 ACME 状态。

`runtime.py check-endpoint` 增加 `--mode http|https`：

- HTTP 模式：通过配置域名/HTTP 端口访问 `/api/public/health`，状态 200。
- TLS 模式：HTTP 返回 301/308，Location 指向配置 HTTPS URL；使用系统信任库验证 HTTPS 握手、域名和 `/api/public/health` 状态 200。
- 超时 300 秒，错误使用 `dns_failed`、`http_endpoint_failed`、`https_certificate_failed`、`acme_not_ready`。TLS 失败时整个 playbook 非零退出，不产生成功记录。

测试入口请求不能偷偷改成直连 Web。非 TLS 环境允许操作者在本地解析域名；检查从目标发起和实际浏览器客户端可达性属于不同验证层次。

- [ ] **Step 4: 运行配置渲染与入口验证测试。**

Run: `python3 -m pytest tests/test_langfuse_templates.py tests/test_langfuse_runtime.py -v`。
隔离环境使用已加载 Caddy 镜像做 validate、HTTP 反代测试；公网 ACME 只在有合法域名且获得部署授权的环境做实际验证。更新知识卡。
完整回归后的授权提交点：`feat: expose Langfuse through HTTP or ACME HTTPS`。

## Task 10: OTLP 根/子 Span 回查和完整模块后检

**Files:**
- Create: `modules/langfuse/files/check_trace.py`
- Create: `modules/langfuse/post_check.yaml`
- Create: `tests/test_langfuse_trace.py`
- Modify: `modules/langfuse/files/runtime.py`

- [ ] **Step 1: 添加真实 HTTP 协议形状的本地回查测试。**

用标准库 `http.server.ThreadingHTTPServer` 在 localhost 随机端口建立 fixture。服务记录 POST 路径、Basic Auth、JSON；GET 先返回 404，再返回仅根 Span，最后返回正确父子关系。调用 `run_check(url, secrets_path, state_path, timeout=5)`，检查只发送一次、轮询 GET、回查成功。

```python
def test_otlp_payload_contains_parent_child(trace_module):
    state = {
        "trace_id": "1" * 32, "root_id": "2" * 16,
        "child_id": "3" * 16, "start_ns": 1700000000000000000,
    }
    body = trace_module.build_payload(state)
    spans = body["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert spans[0]["traceId"] == spans[1]["traceId"] == state["trace_id"]
    assert spans[1]["parentSpanId"] == state["root_id"]
    assert "parentSpanId" not in spans[0]
    assert spans[0]["startTimeUnixNano"] < spans[0]["endTimeUnixNano"]

def test_both_observations_and_parent_relationship_are_required(trace_module):
    state = {"trace_id": "1" * 32, "root_id": "2" * 16, "child_id": "3" * 16}
    trace = {"id": state["trace_id"], "observations": [
        {"id": state["root_id"], "traceId": state["trace_id"], "parentObservationId": None},
        {"id": state["child_id"], "traceId": state["trace_id"], "parentObservationId": "bad"},
    ]}
    assert trace_module.matches(trace, state) is False
    trace["observations"][1]["parentObservationId"] = state["root_id"]
    assert trace_module.matches(trace, state) is True
```

补充 401 不重试、POST 207 内错误失败、TLS 错误不能绕过、只有 root 超时、错误父子关系、断点续查、报告中不包含 secrets。Run:
`python3 -m pytest tests/test_langfuse_trace.py -v`，Expected: 文件不存在。

- [ ] **Step 2: 实现 OTLP JSON payload 和回查谓词。**

```python
def build_payload(state):
    def span(span_id, name, offset, parent=None):
        result = {
            "traceId": state["trace_id"], "spanId": span_id,
            "name": name, "kind": 1,
            "startTimeUnixNano": str(state["start_ns"] + offset),
            "endTimeUnixNano": str(state["start_ns"] + 1000000 + offset),
            "status": {"code": 1},
            "attributes": [
                {"key": "langfuse.environment", "value": {"stringValue": "infraai-post-check"}}
            ],
        }
        if parent is not None:
            result["parentSpanId"] = parent
        return result
    return {"resourceSpans": [{
        "resource": {"attributes": [
            {"key": "service.name", "value": {"stringValue": "infraai-runtime-check"}}
        ]},
        "scopeSpans": [{
            "scope": {"name": "infraai.runtime", "version": "1.0"},
            "spans": [
                span(state["root_id"], "runtime-check-root", 0),
                span(state["child_id"], "runtime-check-child", 100000, state["root_id"]),
            ],
        }],
    }]}

def matches(trace, state):
    if trace.get("id") != state["trace_id"]:
        return False
    observations = {item.get("id"): item for item in trace.get("observations", [])}
    root = observations.get(state["root_id"])
    child = observations.get(state["child_id"])
    return bool(
        root and child
        and root.get("traceId") == child.get("traceId") == state["trace_id"]
        and root.get("parentObservationId") in (None, "")
        and child.get("parentObservationId") == state["root_id"]
    )
```

同文件导出 `load_secrets(path)`、`request_json(url, method, auth, body=None)`、
`save_state(path, state)`、`run_check(url, secrets_path, state_path, timeout=120)`。
所有接口由测试覆盖，不在生产文件加入测试凭据。

- [ ] **Step 3: 实现有界写入、回查和断点续查。**

`run_check` 初始化 `uuid.uuid4().hex` 作为 trace ID，`secrets.token_hex(8)` 作为 root/child ID，`time.time_ns()` 作为时间；首次网络请求前原子保存 root:root `0600` 的 state JSON。state 仅含 ID、时间和 `posted`，不含域名、API Key 或请求头。

读取秘密文件的 `LANGFUSE_INIT_PROJECT_PUBLIC_KEY`/`SECRET_KEY`，构造 HTTP Basic `base64(public:secret)`；仅在内存中使用。请求流程：

```text
POST <Caddy URL>/api/public/otel/v1/traces
Content-Type: application/json
Authorization: Basic ...

GET <Caddy URL>/api/public/traces/<trace_id>
Authorization: Basic ...
```

POST 接受 200/207，但响应 `errors` 非空或 `partialSuccess.rejectedSpans > 0` 视为失败。成功后 state `posted=true`；重入只回查，不重新发 trace。若进程在服务接受请求后、写 posted 前中断，重试相同 trace/span ID，不创建新观测身份。

GET 404 或尚缺子 Span时，每 2 秒重试，最长 120 秒；401/403、非法 JSON、证书失败立即失败。Public API 返回的 `observations` 必须含两个指定 ID 和正确 `parentObservationId`；也分别 GET `/api/public/observations/<root_id>` 和 `/api/public/observations/<child_id>` 核对 trace ID/父子关系，避免只检查 trace 外壳。

成功输出由 `json.dumps({"ok": True, "trace_id": state["trace_id"],
"root_id": state["root_id"], "child_id": state["child_id"]})` 构造；
失败只包含固定错误码。不能输出认证信息和服务异常全文。

CLI 通过 `argparse` 定义必需的 `--url`、`--secrets-file`、`--state-file`，
可选 `--timeout` 默认 120。下一步给出 Ansible 调用，参数全部来自已校验的 module 变量。

- [ ] **Step 4: 编写模块后检。**

```yaml
- name: Verify every runtime unit is active
  ansible.builtin.command:
    argv: [systemctl, is-active, "{{ item }}"]
  loop: "{{ langfuse_units }}"
  changed_when: false

- name: Verify all runtime protocols
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", probe, all]
  changed_when: false
  no_log: true

- name: Verify browser HTTP endpoint
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", check-endpoint, --mode, http]
  changed_when: false

- name: Verify trusted HTTPS endpoint when enabled
  ansible.builtin.command:
    argv: [python3, "{{ langfuse_home }}/runtime.py", check-endpoint, --mode, https]
  when: langfuse_config.tls_enabled
  changed_when: false

- name: Submit and retrieve root and child spans through Caddy
  ansible.builtin.command:
    argv:
      - python3
      - "{{ langfuse_home }}/check_trace.py"
      - --url
      - "{{ langfuse_public_url }}"
      - --secrets-file
      - "{{ langfuse_home }}/secrets.env"
      - --state-file
      - "{{ langfuse_home }}/state/post-check-trace.json"
      - --timeout
      - "120"
  changed_when: false
  no_log: true
```

`langfuse_public_url` 在 `vars.yaml` 按 TLS/端口生成，与 `public_url` 函数测试保持一致。post-check 可单独执行；已成功的 state 支持回查，操作者可指定新的 state 文件产生新的验收 trace。报告包含最小安全 ID 和检查结果，不回传 secrets。

- [ ] **Step 5: 运行 E2E CLI 测试和完整本地回归。**

Run: `python3 -m pytest tests/test_langfuse_trace.py tests/test_langfuse_runtime.py -v`。
Expected: PASS，本地 HTTP fixture 完成请求/回查，未访问真实节点。
知识卡写明 post-check trace 的用途、断点续查与超时错误。
完整回归后的授权提交点：`test: verify Langfuse OTLP parent child traces`。

## Task 11: 数据保留、幂等重入、升级限制与卸载

**Files:**
- Create: `modules/langfuse/uninstall.yaml`
- Modify: `modules/langfuse/pre_check.yaml`
- Modify: `modules/langfuse/files/runtime.py`
- Modify: `tests/test_langfuse_runtime.py`
- Modify: `docs/components/langfuse/langfuse.md`

- [ ] **Step 1: 写入数据保留与升级边界测试。**

测试初始化前后秘密字节不变、相同版本不重复 load 镜像/解压/重启、数据目录始终不出现 `state: absent`。已有版本与目标 PostgreSQL 主版本不同、ClickHouse 降级或 Langfuse 非受支持升级时预检拒绝，不能执行旧镜像去试探新 schema。

```python
def test_uninstall_preserves_all_persistent_paths():
    import yaml
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    play = yaml.safe_load((root / "modules/langfuse/uninstall.yaml").read_text())[0]
    assert play["vars"]["langfuse_enable_uninstall"] is False
    text = (root / "modules/langfuse/uninstall.yaml").read_text()
    assert "langfuse_data_dir" not in text
    assert "secrets.env" not in text
    assert "docker volume" not in text
```

Run 对应测试，Expected: 卸载文件缺失。

- [ ] **Step 2: 实现只移除 unit/容器的卸载。**

默认 `langfuse_enable_uninstall: false`，未启用时 `meta: end_play`。显式启用后按反向顺序 stop/disable Caddy、Worker、Web、MinIO、ClickHouse、Redis、PostgreSQL，清理固定同名容器和 `/etc/systemd/system/langfuse-*.service`，daemon-reload。

不删除数据目录、密钥、配置、ACME 状态、二进制版本目录、日志或共享镜像。重新部署可以继续使用原有数据。服务已经不存在时只接受“该服务不存在”的状态，不用 blanket `ignore_errors` 忽略权限、Docker 或 systemd 错误。

- [ ] **Step 3: 写入成功部署版本记录并明确回滚限制。**

后检成功后写 root `0600` 的 `state/deployed-versions.json`，只记录版本/image ID/schema compatibility policy。首次支持全新安装与同版本重入。原生二进制可以保留旧版本，但回退前必须判断其数据格式兼容；Langfuse 已执行 migration 后不承诺直接镜像降级。

知识卡写明：升级前由操作者手动备份/验证；本期不提供自动备份、恢复或任意版本回滚。失败安装不删除数据，保留可诊断状态，使用同版本修复后重入。真正数据清除需要单独操作，不隐藏在 `uninstall.yaml` 中。

- [ ] **Step 4: 验证不变更配置时的第二次部署。**

在隔离环境记录数据文件摘要、密钥摘要、unit `ActiveEnterTimestamp`、镜像 ID，重复执行 `deploy.yaml --skip-tags download`，比较四项不变。post-check 查询产生的测试数据/日志可以变化，不能要求整个数据目录字节不变。

运行本地测试、更新知识卡、完整门禁；授权提交点：
`feat: preserve runtime data across redeploy and uninstall`。

## Task 12: 完成文档、发布边界与控制端静态验收

**Files:**
- Modify: `README.md`
- Modify: `TEST.md`
- Modify: `docs/components/langfuse/langfuse.md`
- Modify: `docs/guides/ansible-conventions.md`
- Modify: `docs/guides/offline-packaging.md`
- Modify: `docs/guides/test-environment.md`
- Modify: `tests/test_release_package.py`
- Conditional Modify: `modules.list`（仅执行者已获得显式启用授权时）

- [ ] **Step 1: 更新过期能力断言，增加发布内容测试。**

现有 `test_release_package.py` 强制文档包含“Langfuse 将在后续阶段实施”的表述，实施后必须改为精确能力合约，保留 GPU 清理断言。只保留 Agent/模型集成属于未来阶段的描述：

```python
def test_readme_documents_cpu_observation_runtime():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "单节点 CPU" in readme
    assert "Langfuse" in readme
    assert "HTTP" in readme and "HTTPS" in readme
    assert "GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除" in readme
    assert "Langfuse 及其依赖的单节点 CPU 运行时迁移将在后续阶段" not in readme
```

扩展现有归档测试，在 `entries` 中验证 `modules/langfuse/` 下的 playbook、模板、helper、vars 和 `tools/langfuse/package_artifacts.py` 存在；`docs/`、`tests/`、`AGENTS.md`、缓存仍不进入包。检查任何 entry 不包含 `secrets.env`、`.env` 生成文件、验收 state、制品准备目录或实际数据库数据。

不因为新增模块而重写 `package.sh`；若实际测试证明现有边界会收入新增生成文件，只按失败证据定点修正排除规则并新增回归用例。测试产生的 archives/cache 使用临时目录或按现有测试 finally 清理。

- [ ] **Step 2: 写完组件知识卡和相关指南。**

知识卡严格按 `docs/_template/component.md` 填写所有章节，包含：

- 六个制品的版本、架构、实际 SHA-256、官方来源、目标文件与镜像 ID。
- 七个服务的交付形态、unit、数据/配置/日志路径、用户归属。
- 八项 import 顺序、健康等待、独立初始化和重启关系。
- 每个公开配置字段、默认值、domain 必填、Worker 健康端口。
- HTTP 默认行为、TLS 的 DNS/ACME 条件、非标准端口映射条件。
- 前置系统/Python/Docker 环境；只声称 Langfuse 模块安装不联网。
- 初始管理员/API Key 在目标受限文件中，操作者通过批准的权限方式获取，不在文档演示真实值。
- 日志、状态、后检、trace 回查、同版本重入、升级限制、失败恢复、保留数据的卸载。

离线指南补充 `docker save | gzip`、native archive、实际 checksum 生成、两端复核、混合交付、联网准备和离线安装边界。README/测试指南明确本期不部署 Agent 或模型，并提供直接模块命令。

- [ ] **Step 3: 处理 `modules.list` 集成授权。**

已有明确启用授权时，在 `docker` 之后的适当位置加入单个 `langfuse`，不启用/排列内部依赖为独立顶层模块。建议最终相关顺序：

```text
base
docker
registry
langfuse
#python_base
#qdrant
```

没有授权则保持 `modules.list` 原样，文档给出直接模块命令和操作者启用方式。两种路径都必须覆盖模块内部导入顺序和单节点配置测试；不修改 `install.sh`、`download.sh` 的状态行为。

模块迭代路径测试使用临时 `modules.list`，断言 `docker` 先于 `langfuse`、只有一个 `langfuse`，并确认安装命令跳过 download tag。不能为了测试偷偷改真实模块清单。

- [ ] **Step 4: 运行 Python 回归和全部 Ansible 静态语法检查。**

在临时目录生成不含真实节点的检查库存：

```yaml
all:
  hosts:
    syntax-node:
      ansible_connection: local
  children:
    langfuse:
      hosts:
        syntax-node:
  vars:
    ansible_user: root
    base_deploy_dir: /opt/infra
    base_tmp_dir: /opt/infra/tmp
    base_log_dir: /opt/infra/log
    data_dirs: [/data]
    download_dir: /tmp/langfuse-offline
    download_url: https://artifacts.example.invalid
    langfuse_defaults:
      tls_enabled: false
      http_port: 80
      https_port: 443
      web_port: 3000
      worker_port: 3030
      postgres_port: 5432
      redis_port: 6380
      clickhouse_http_port: 8123
      clickhouse_native_port: 19000
      minio_api_port: 9000
      minio_console_port: 9001
    langfuse_settings:
      domain: runtime.example.test
```

给临时库存文件设置绝对路径变量 `LANGFUSE_SYNTAX_INVENTORY`，执行：

```bash
python3 -m pytest tests -v
for play in modules/langfuse/*.yaml; do
  if [ "$(basename "$play")" != vars.yaml ]; then
    ansible-playbook --syntax-check -i "$LANGFUSE_SYNTAX_INVENTORY" "$play"
  fi
done
bash tools/verify_release.sh
git diff --check
```

Expected: pytest 全绿；每个 playbook syntax check 成功；verifier 输出
`[verify] OK: release package excludes development assets.`；无空白错误。
syntax check 不执行 playbook，不下载、不 SSH、不修改主机。

- [ ] **Step 5: 检查安装离线边界和最终改动范围。**

```bash
rg -n 'docker[[:space:]]+pull|docker[[:space:]]+compose|pip[[:space:]]+install|curl|wget' modules/langfuse
git diff --name-only
git status --short
```

Expected: 安装模块中没有联网获取/Compose 命令；官方镜像内健康代码不属于项目 shell 搜索结果。`get_url` 仅存在于 tagged `download.yaml`。所有待提交内容为预期源码/文档，不含生成库存地址、凭据、归档或缓存。

在用户授权提交后，按具体文件 staging，创建新提交，不跳 hooks，不 push。
授权提交点：`docs: document and validate CPU observation runtime`。

## Task 13: 制品就绪后，单独授权 `single-x86` 实机验收

**Files:**
- Verify: `modules/langfuse/`、`docs/components/langfuse/langfuse.md`
- Local-only: 操作者配置、生成库存、脱敏验收记录；不提交真实地址或秘密

- [ ] **Step 1: 汇总可供批准的具体部署内容。**

向用户提供：目标别名 `single-x86`、七个 unit、数据/配置目录、全部计划监听端口、HTTP/TLS 模式、六个真实制品与校验状态、本地测试和发布检查结果。此时才请求修改目标的明确授权；依据是设计文档的 live acceptance 条款，不是日常可逆文件操作需要批准。

没有授权时停在“实现和离线制品完成，实机验收未执行”，不连接目标进行安装或远程包装制品。

- [ ] **Step 2: 获得授权后复核目标和离线物料。**

只在操作者本地配置中填写主机和域名。目标核对 Linux/x86_64、Docker、systemd、Python、磁盘、当前端口占用、已有运行时数据。逐一计算最终归档 SHA-256，确保与模块和知识卡一致。

ACME 模式必须确认域名实际解析与验证流量映射。HTTP-only 离线部署可完全阻断目标公共互联网；TLS 模式只保留 ACME 必需网络，不能宣称证书签发无需外网。

- [ ] **Step 3: 执行配置和模块部署。**

```bash
PYTHONPATH=. python3 config/configure.py -c base
PYTHONPATH=. python3 config/configure.py -c docker
PYTHONPATH=. python3 config/configure.py -c langfuse
python3 ansible/gen.py inventory
ansible-playbook -i ansible/inventory.yaml modules/langfuse/pre_check.yaml
ansible-playbook -i ansible/inventory.yaml modules/langfuse/deploy.yaml --skip-tags download
ansible-playbook -i ansible/inventory.yaml modules/langfuse/post_check.yaml
```

Expected: 所有 unit active；所有依赖认证探测成功；默认 HTTP 200，或 TLS 模式 HTTP 正确重定向且 HTTPS 受信任；OTLP trace/root/child 全部经 Public API 可读取。

- [ ] **Step 4: 验证重入、重启顺序和断点恢复。**

同版本重复部署，秘密和持久数据保留，不变服务不重启；只改变 Redis 配置时，重启 Redis 及 Web/Worker/Caddy 消费链，PostgreSQL/ClickHouse/MinIO 不重启。改变 Worker 配置只重启 Worker；Caddy 配置只重启 Caddy。

在目标授权范围内模拟一个依赖暂时不可用并恢复，确认自身 unit 重启、应用重连和新 trace 通过。健康门禁失败时 playbook 非零返回，修复后重入成功。重新运行 CLI 指定新 state 文件，确认本次验收写入的新 trace 可回查。

保留数据卸载测试优先在可丢弃副本做；不能把“部署授权”解释为可删除实际数据。

- [ ] **Step 5: 实际验证 TLS 或记录精确验收范围。**

目标有已授权域名/DNS/公网验证条件时执行 `tls_enabled: true` 的 ACME 和 HTTPS 验证，并在同等授权的可丢弃配置中确认错误域名不回退 HTTP。没有这些条件时记录 HTTP 验收通过、HTTPS 仅静态/配置验证，不能标成完整 HTTPS 实机验收通过。

恢复到用户选择的最终配置，不擅自把 HTTP 部署永久改为 TLS。

- [ ] **Step 6: 输出脱敏验收结果。**

记录固定版本/制品 checksum、unit 状态、协议检查、HTTP/HTTPS 结果、root/child ID、重入和恢复结果；不记录实际主机地址、用户身份、API Key、密码或认证请求头。只有授权的目标验收和必需的本地检查均通过，才能声明对应范围完成。

## 规格覆盖与执行检查点

| 设计要求 | 实施任务与证据 |
| --- | --- |
| 一个组件、七个独立服务、混合交付 | 1、3、5，制品合约和 unit 渲染 |
| 单节点、无环境地址默认值 | 2、3，配置/库存/架构回归 |
| 目标端一次生成、秘密复用 | 4、7、11，权限/原子性/重入测试 |
| 四项依赖健康后初始化再启动应用 | 3、6、7、8，导入顺序和实际协议探测 |
| HTTP 默认、可选 ACME、TLS 不降级 | 9、10、13，反代/重定向/受信任证书验证 |
| 固定版本、架构文件名、真实 SHA-256 | 1、3，实际归档和两端校验 |
| 安装不联网、不使用 Compose | 3、5、12、13，命令合约和离线部署 |
| 首盘存储、日志约定、不删持久数据 | 5、11、13，目录/卸载/重入验证 |
| PostgreSQL/ClickHouse/Redis/MinIO 初始化 | 6、7，schema、query_log、AOF、IAM/bucket |
| 可配置直接服务端口和开放监听 | 2、5、6、8、9，渲染和端口/协议验证 |
| 直接消费者重启与故障恢复 | 5、11、13，PartOf/After/健康门禁和实际恢复 |
| Python 回归与模板/Ansible 静态检查 | 每项任务及 12 |
| 七项 unit active、端到端根/子 Span | 10、13，OTLP 和 Public API 回查 |
| 发布边界、知识卡与指南 | 1 起逐步更新，12 最终门禁 |
| 实机部署独立授权 | 13，制品就绪后请求目标修改授权 |

- [ ] 每个任务按“失败测试 → 最小实现 → 定向绿灯 → 必需回归 → 更新知识卡”推进。
- [ ] 需要提交的任务在完整 pytest 和发布检查通过后再提交；不提交红灯、归档、缓存或凭据。
- [ ] 可并行开展配置和制品准备；unit/初始化/应用之间按依赖顺序串行衔接。每项任务由新子代理实现时，先复核规格再复核代码，避免共享文件同时写入。
- [ ] 本地实现完成和实机验收是两个检查点。不能用本地静态检查代替真实离线安装/HTTP/TLS/trace 验收。
- [ ] 所有测试通过后再报告通过状态；未执行的制品、Linux 服务或 TLS 验证明确列为未执行。
