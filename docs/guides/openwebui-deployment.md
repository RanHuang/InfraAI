# Open WebUI 部署到新环境

面向个人使用、单人串行聊天，通过独立的 Compose 工具连接 OpenRouter，
不进入 InfraAI 的 Ansible 安装流程。访问与维护见 [使用说明](openwebui-usage.md)。

固定镜像以 [release.env](../../tools/openwebui/release.env) 为准；
应用开关以 [compose.yaml](../../tools/openwebui/compose.yaml) 为准；
实例参数以 [deployment.env.example](../../tools/openwebui/deployment.env.example) 为准。
每个新目标环境都需执行本页末尾的实机验收。

## 准备目标环境

- Linux `x86_64`，Docker Engine 可用，Docker Compose 插件至少 `2.30.0`
  （模板的 `env_file.format: raw` 需要此版本），Python 至少 `3.9`。
- 部署账号可以 SSH 登录并运行 Docker；Python 管理命令始终用该账号执行。
  Docker 如果需要提权，先由管理员配置访问权限，不用 `sudo python3` 改变数据归属。
- 可访问 GHCR 拉取镜像及 OpenRouter HTTPS API，持有有效 OpenRouter Key。
  本方案不部署模型权重和本地推理服务。
- 数据根目录默认 `/data00`，必须已存在、是目录、归部署账号所有且可写。
  空间须容纳镜像、应用数据、完整快照和恢复时保留的一份旧数据。

先在目标机检查：

```bash
uname -m
python3 --version
docker info
docker compose version
stat -c '%U %a %n' /data00
ss -ltn 'sport = :3000'
```

数据根目录缺失或归属不符时，先由操作者确定位置并请管理员处理。
`prepare` 会拒绝不合格目录，不会自行创建或调整数据根目录。

## 复制模板并配置

以下命令在本地仓库根目录运行，替换 `SSH_TARGET`：

```bash
SSH_TARGET='部署账号@服务器地址'
ssh "$SSH_TARGET" 'mkdir -p "$HOME/InfraAI/tools/openwebui"'
scp tools/openwebui/{compose.yaml,release.env,deployment.env.example,manage.py} \
  "$SSH_TARGET:InfraAI/tools/openwebui/"
```

默认部署目录为 `~/InfraAI/tools/openwebui`。使用已明确指定的其他目录时，
调整传输目的地及 `APP_DIR`，保持部署代码与数据分开。
新环境只复制模板，不复用其他实例的密钥、数据库或备份。

登录目标机后执行：

```bash
APP_DIR="$HOME/InfraAI/tools/openwebui"
cd "$APP_DIR"
umask 077
cp deployment.env.example deployment.env
${EDITOR:-vi} deployment.env
python3 manage.py prepare
```

按示例编辑实例参数，数据根目录使用真实绝对路径。
`prepare` 检查根目录并创建专用子目录；首次输入不回显的 OpenRouter Key，
生成私有 `runtime.env`，再次执行复用原密钥。已有非空数据缺少原密钥时拒绝初始化。

保持 `PROJECT_NAME` 与 `DATA_ROOT` 稳定；修改它们属于实例迁移。
默认模型选择与目录行为见 [模型目录与上下文](openwebui-usage.md#模型目录与上下文)。

## 拉取并启动

在目标机部署目录运行：

```bash
docker compose --env-file release.env --env-file deployment.env config --quiet
docker compose --env-file release.env --env-file deployment.env pull
docker compose --env-file release.env --env-file deployment.env up -d
docker compose --env-file release.env --env-file deployment.env ps
curl --fail http://127.0.0.1:3000/ready
```

改过 `HOST_PORT` 时调整检查地址。等待状态为 `healthy` 且 `/ready` 返回 200，
容器仅处于 `running` 不代表应用已就绪。
启动失败时查看服务日志，排障入口见 [使用说明](openwebui-usage.md)。

## 首次登录与验收

按 [使用说明的 SSH 命令](openwebui-usage.md#ssh-隧道与浏览器访问)
建立转发并访问网页。空数据库第一次访问允许本人创建首个管理员；之后注册关闭。

在每个新环境核验以下实际行为：

1. 服务器只在 `127.0.0.1` 的配置端口监听，SSH 转发后本地可访问。
2. 首个管理员能登录，后续注册关闭，匿名无法访问受保护的聊天 API。
3. 下拉列表能搜索 OpenRouter 目录中的模型；选择一项完成中文流式聊天。
   同一聊天进行一轮上下文回忆，检查 Markdown、代码块及错误提示。
4. 刷新页面、重连 SSH 后历史仍在；重建容器后账号和历史仍在。
5. 执行完整停写备份和同目标恢复，在恢复后实际退出并用原密码重新登录，
   核对历史和模型参数。

真实生成会产生上游费用。要求固定提供商时，按使用说明设置路由，
并用 OpenRouter 对应请求的 generation 记录核对实际 provider。

## 升级与迁移

升级前完成可校验备份，检查新版本的数据迁移和配置兼容性，再调整固定镜像引用并重建。
数据库升级后回退时，应一并恢复旧镜像配置和对应的旧数据快照。

跨主机迁移历史数据需单独安排：保留原应用密钥、验证快照、
明确目标归属与镜像引用，再验证登录和历史。管理脚本只支持同目标布局恢复，
具体限制见 [备份与恢复](openwebui-usage.md#备份与恢复)。
