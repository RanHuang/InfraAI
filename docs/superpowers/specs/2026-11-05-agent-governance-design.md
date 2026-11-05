# InfraAI Agent 研发协作与质量治理设计

## 背景

InfraAI 将重新定位为单节点 CPU 机器上的 AI Agent 开发基础设施部署工程。第一阶段不迁移运行组件，而是先建立可由 Coding Agent 持续执行的研发协作规则、知识沉淀方式与发布质量门禁。

当前仓库仍是旧式多节点部署工程，并包含 GPU 和本地模型部署实现。本设计不删除这些实现，也不迁移参考工程中的 CPU 组件；两者都属于后续独立阶段。

## 目标

1. 将参考工程中已验证的 Agent 协作规则迁移并适配到 InfraAI。
2. 建立部署组件、过程文档和发布产物之间的明确边界。
3. 为发布包增加可重复执行的边界校验和自动化回归测试。
4. 建立新增或维护 Ansible 组件时可直接遵循的文档规范。
5. 在不改变现有部署行为的前提下完成上述治理改造。

## 非目标

- 不删除 GPU、CUDA、NVIDIA、vLLM、Ollama、本地模型、embedding 或 reranker 相关内容。
- 不迁移 Docker、Python、系统初始化、Langfuse 或其他 CPU 基础设施组件。
- 不引入 `feature/`、`infra-access`、Kubernetes、MySQL、Redis 等参考工程的运行代码。
- 不调整 `modules.list`、`install.sh`、`download.sh` 的执行逻辑。
- 不修改组件版本、下载地址、Ansible inventory 或目标机器配置。

## 方案

采用选择性治理迁移：复用参考工程的协作原则和质量门禁模式，但只添加当前阶段实际需要的最小文件。所有迁入文档必须使用 InfraAI 的名称、目录和脚本事实，不能复制尚不存在的组件清单或运行路径。

### 协作规范

新增根目录 `AGENTS.md`，作为所有 Coding Agent 的仓库约定：

- 定义 `modules/`、`docs/`、`tests/` 与 `tools/` 的职责及是否属于发布产物。
- 要求组件部署逻辑变更同步更新对应组件知识卡。
- 限制发布相关改动的范围，并要求提交前执行发布包校验。
- 规定新增组件时同步更新组件清单、用户文档和知识卡。
- 明确当前目标是单节点 CPU AI Agent 基础设施，但不将该定位伪装成已完成的组件迁移。

### 知识库

新增以下开发期文档，不随发布包分发：

- `docs/_template/component.md`：组件知识卡模板，记录版本、离线物料、部署路径、升级与排错经验。
- `docs/guides/ansible-conventions.md`：现有 playbook 的目录骨架、配置分层和执行链路。
- `docs/guides/offline-packaging.md`：离线物料命名、下载来源、校验与发布前检查的通用规则。不得写入环境凭据、具体节点地址或未经确认的对象存储信息。
- `docs/guides/test-environment.md`：本地或测试机器的通用验证前置条件，不记录真实 IP、账号或密码。
- `TEST.md`：从发布包解压、配置、下载和安装的人工验证骨架，只引用现有脚本和当前工程可用配置。

### 发布边界

当前 `package.sh` 使用 `gtar` 打入整个仓库。第一阶段将只为开发资产增加排除项：

- `docs/`
- `AGENTS.md`
- `tests/`
- `.pytest_cache/`
- Python 缓存目录与字节码
- Git 元数据

生产部署所需的 `modules/`、`ansible/`、`config/`、`utils/`、根目录脚本和运行时 `tools/` 必须仍保留在发布包中。校验器不要求不存在的 `infra-access` 等参考工程运行路径。

新增 `tools/verify_release.sh`。该脚本可接收已有 tar 包路径；未提供路径时调用 `package.sh` 生成 latest 包。它列出 tar 内容并在检测到任何禁止路径、缓存目录或 Python 字节码时以非零状态退出。

### 自动化测试

新增最小 pytest 测试集，覆盖静态且稳定的发布边界契约：

1. `package.sh` 排除全部开发资产和 Python 缓存。
2. `tools/verify_release.sh` 检查全部禁止路径，并在无入参时构建后校验。
3. `AGENTS.md` 指向实际存在的治理脚本和文档路径。

测试不连接远程节点、不下载物料、不调用 Ansible，也不依赖目标机器状态。发布脚本的实际 tar 内容由 `bash tools/verify_release.sh` 覆盖验证。

## 文件边界

| 路径 | 本阶段责任 | 发布包 |
| --- | --- | --- |
| `AGENTS.md` | Coding Agent 协作和提交前规则 | 否 |
| `docs/` | 组件知识与开发规范 | 否 |
| `tests/` | 自动化质量回归 | 否 |
| `tools/verify_release.sh` | 发布产物边界校验 | 是 |
| `package.sh` | 增加开发资产排除，不改变包名或发布流程 | 是 |

## 验收标准

1. 根目录存在适配 InfraAI 的 `AGENTS.md`，其所有引用路径均存在。
2. `docs/` 中存在组件知识卡模板、Ansible 约定、离线制包与测试环境指南。
3. `package.sh` 生成的 tar 包不包含 `docs/`、`AGENTS.md`、`tests/`、`.git/`、Python 缓存或字节码。
4. `bash tools/verify_release.sh` 对新生成的发布包返回零状态。
5. pytest 测试通过，且无需网络、远程 SSH 或部署目标机器。
6. `modules.list`、`install.sh`、`download.sh`、现有组件目录及目标部署配置未被本阶段改动。

## 后续阶段

在本设计及其实施完成后，下一阶段单独设计并实施：

1. 删除所有 GPU 依赖组件、脚本、inventory 引用和文档信息。
2. 以单节点 CPU 为约束迁入系统初始化、Docker、Python 环境和 Langfuse 所需依赖。
3. 为新运行组件分别编写知识卡、离线物料校验和部署回归验证。

