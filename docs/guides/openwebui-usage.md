# Open WebUI 日常使用与维护

访问链路为：本地浏览器 → SSH 本地端口转发 → 服务器回环端口 → Open WebUI →
OpenRouter。关闭 SSH 隧道只会断开本地访问，服务器容器仍继续运行。
新环境的首次部署见 [部署指南](openwebui-deployment.md)。

## SSH 隧道与浏览器访问

在本地终端执行，替换 `SSH_TARGET`，保留此终端：

```bash
SSH_TARGET='部署账号@服务器地址'
ssh -N -T \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -L 127.0.0.1:3000:127.0.0.1:3000 \
  "$SSH_TARGET"
```

浏览器访问 **http://127.0.0.1:3000**。用 `Ctrl+C` 停止转发，重新执行即可重连。
这里的“SSH 代理”是端口转发，不是浏览器 HTTP/SOCKS 代理，无需修改浏览器代理设置。
`SSH_TARGET` 也可填写 SSH 配置中的别名。

如果本地 3000 被占用，把转发改为
`-L 127.0.0.1:3001:127.0.0.1:3000`，访问 **http://127.0.0.1:3001**；
相应更新应用的 `WEBUI_URL`。服务器端口改过时替换最后的 3000，继续只绑定回环地址。

## 服务器上的命令入口

另开终端登录服务器。新模板默认目录为 `~/InfraAI/tools/openwebui`；
已部署实例若采用 `/opt/infra/openwebui`，将下面 `APP_DIR` 改为该路径：

```bash
APP_DIR="$HOME/InfraAI/tools/openwebui"
cd "$APP_DIR"

# deployment.env 为新模板的实例配置。
dc() {
  if [ -f deployment.env ]; then
    docker compose --env-file release.env --env-file deployment.env "$@"
  else
    docker compose --env-file release.env "$@"
  fi
}

dc ps
curl --fail http://127.0.0.1:3000/ready
```

后续命令在此目录执行；`dc` 只在当前 shell 有效，检查地址按服务器端口调整。

## 配置、重启与重建

| 要调整的内容 | 新模板的位置 | 操作 |
| --- | --- | --- |
| 端口、本地 URL、默认模型 | `deployment.env` | 编辑后重建 |
| OpenRouter 连接、模型目录、功能开关 | `compose.yaml` | 编辑后重建 |
| 固定镜像引用 | `release.env` | 备份后按升级流程拉取、重建 |
| OpenRouter Key、应用密钥 | `runtime.env` | Key 可轮换；保留原应用密钥 |
| 各模型 provider、输出参数 | 管理员的模型设置 | 保存后用新聊天核对 |

编辑前保留私有配置副本。既有实例没有 `deployment.env` 时，
端口、URL 和默认模型仍编辑原 `compose.yaml`，保持原数据挂载路径。

```bash
${EDITOR:-vi} compose.yaml
dc config --quiet
dc up -d
dc ps
```

配置或环境变量修改后用 `up -d` 让 Compose 重建变化的容器；
需要强制重建时用 `dc up -d --force-recreate`。
`dc restart openwebui` 只重启当前容器，不会应用新的环境变量。

连接和应用开关在启动时服从配置文件（`ENABLE_PERSISTENT_CONFIG=false`），
界面修改不能作为重建后仍生效的依据；模型参数仍保存在数据库中。

## 模型目录与上下文

模板的 [连接配置](../../tools/openwebui/compose.yaml) 使用空 `model_ids` 自动获取目录。
刷新网页、打开新聊天，在下拉列表搜索选择；目录有缓存，数量随上游变化。
`DEFAULT_MODELS` 可留空或填写默认模型 ID，不限制可选列表。

模板关闭自动上下文压缩，不额外设置输出 token 上限或上下文窗口。
旧模型、用户或聊天参数中保存过的 `max_tokens`、`max_completion_tokens`
及上下文覆盖需要另行清除；上游模型和提供商自身的容量限制仍有效。

如需限定某一模型的实际提供商，在管理员模型设置的自定义参数中填写，例如：

```json
{"provider":{"only":["提供商标识"],"allow_fallbacks":false}}
```

用 OpenRouter 认可的提供商标识替换占位符。此限制只属于保存该参数的模型，
其他模型不会继承；关闭 fallback 后，该提供商不可用时请求会失败。

## Key 轮换

在服务器上编辑私有 `runtime.env` 中的 `OPENAI_API_KEYS`，
保留 **`WEBUI_SECRET_KEY` 原值**，然后重建：

```bash
${EDITOR:-vi} runtime.env
chmod 600 runtime.env
# 新模板可复核格式和目录；既有实例没有 manage.py 时跳过此行。
python3 manage.py prepare
dc up -d
```

Key 不进入命令参数、聊天、Git 或部署包；Compose 检查用 `config --quiet`，
避免完整配置输出包含展开后的密钥。

## 备份与恢复

用当前部署账号运行 [manage.py](../../tools/openwebui/manage.py)：

```bash
python3 manage.py backup
# 填写上一步打印的完整路径。
SNAPSHOT='/数据根目录/openwebui/backups/快照目录'
python3 manage.py verify-backup "$SNAPSHOT"
python3 manage.py restore "$SNAPSHOT"
dc ps
curl --fail http://127.0.0.1:3000/ready
```

备份短暂停止服务，复制完整数据和运行配置、记录 SHA-256 后重新启动；
失败时保留未完成目录，无有效清单的目录不能恢复。
快照包含账号、聊天和密钥，目录保持 0700、文件 0600，异机存储使用受控的加密位置。
镜像不在快照内，须另行确保固定引用可取得。

恢复先检查清单、哈希及相同的 `PROJECT_NAME`、`DATA_ROOT`，通过后才停止容器。
旧数据和旧配置保留在隔离目录，恢复快照后启动；失败时先检查隔离目录和容器状态，
不要对部分恢复的数据盲目重启或删除旧目录。恢复后的登录、历史验收见部署指南。

**不要直接对原快照打开 SQLite，即使使用 `mode=ro`。** SQLite 仍可能改写
`webui.db-shm`，使原哈希失效。需要查询内容或执行 integrity 检查时，
把 `webui.db` 及同名 `-wal`、`-shm` 文件一起复制到私有临时目录，
只对副本查询；核对原快照始终使用 `verify-backup`。
校验失败时保留证据并使用新的完整快照，不能重算原清单掩盖文件变化。

已部署实例若仍使用原 `backup.sh`，继续在其部署目录执行 `bash backup.sh`，
并配套使用原恢复流程。旧快照与新 `manifest.json` 格式不同，不能直接用新脚本恢复。

## 停止服务与排障

```bash
dc stop openwebui
dc start openwebui
# 查看状态与近期日志。
dc ps
dc logs --tail 100 openwebui
dc stats --no-stream
```

`dc down` 删除本 Compose 实例的容器和网络，bind mount 数据仍在；
重新 `dc up -d` 可启动。不要用删除数据目录或应用密钥的方式重试启动。

本地访问失败时，先看隧道终端是否因端口占用或 SSH 断开而退出，
再在服务器检查 `/ready`。服务器健康而本地失败，优先核对转发两端端口。
模型列表为空时检查 API 连接开关、空白名单、Key 和服务器到 OpenRouter 的连通性；
聊天失败时核对上游额度、模型是否仍可用及 provider 参数。
分享日志或配置前先脱敏。
