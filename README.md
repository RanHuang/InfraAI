# InfraAI

在 Linux 单节点 CPU 机器上部署 AI Agent 所需的基础设施，通过 Ansible、Shell 和 Python 编排。
Langfuse Web/Worker 使用独立的 PostgreSQL、Redis、ClickHouse、MinIO 和 Caddy 组件。

## 部署

使用可丢弃的测试节点先验证。Linux 控制端需具备 Bash、SSH、sudo、wget；目标端需运行 systemd，
部署账号可免密 SSH 登录并免密 sudo。当前观测组件仅支持 Linux `x86_64`，
目标端还需 `/usr/bin/python3`，Docker 可由组件安装。

部署包默认放在部署账号的 `~/InfraAI`；用户明确指定其他位置时才使用该位置。
持久化数据根目录默认是 `/data00`，执行前必须由操作者创建并确保归部署账号所有且可写。
若该目录不存在、不是目录或权限不符，`prepare.sh` 会失败而不会创建或修改数据根目录。

在仓库或部署包根目录执行：

1. 编辑 `conf.yaml`：替换示例节点和数据盘路径，填写 `langfuse.domain`（不带协议或端口）。
2. 检查 `modules.list` 的启用组件和依赖顺序；按环境配置 `utils/base.sh` 的 `DOWNLOAD_URL`。
3. 执行准备、配置、下载、安装：

```bash
bash prepare.sh
bash configure.sh
bash download.sh
bash install.sh
```

`prepare.sh` 准备控制端 Python/Ansible、jq/yq 和下载目录；`configure.sh` 生成库存并写入
`~/.ansible.cfg`。其 SSH 密钥路径来自 `ansible/ansible.cfg.tpl`，须与部署账号匹配。
下载脚本使用组件下载标记，安装脚本使用 `status.json` 断点续跑；
安装完成后会拒绝再次安装并禁用 `configure.sh`。组件复查或重部署可直接执行相应 playbook。

Langfuse 入口固定为 `/langfuse`，默认 HTTP；启用 `langfuse.tls_enabled` 后使用 ACME HTTPS。
准备阶段及 base 的系统包安装仍可能联网，观测组件跳过 `download` 标签后使用本地制品安装。

## 发布与维护

独立的 Open WebUI + OpenRouter 工具见 [部署指南](docs/guides/openwebui-deployment.md)；
SSH 访问、配置和备份恢复见 [使用说明](docs/guides/openwebui-usage.md)。

在装有 GNU tar（命令名 `gtar`）的环境执行 `bash package.sh` 生成部署包，
执行 `bash tools/verify_release.sh` 构建并校验发布边界。

组件版本、物料和默认参数以 `modules/<组件>/vars.yaml` 为准，部署顺序以 `modules.list` 为准。
源码仓库的 [文档索引](docs/index.md) 提供开发、制包、测试和组件维护入口；文档库不随部署包分发。
