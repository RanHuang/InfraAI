# 测试指南

## 环境

本项目可通过本机 SSH 别名 `tencent` 免密登录 Linux x86_64 测试节点。
先执行 `ssh -o BatchMode=yes tencent 'id; uname -sm; ls -ld ~/InfraAI /data00'` 核对环境。
部署包放在登录账号的 `~/InfraAI`，执行前核实 `/data00` 是该账号所有的可写目录。
节点上可能已有运行中的服务。验证全新安装、故障恢复或卸载时，使用独立的服务名、
端口、程序目录和数据子目录，避免修改已有实例。

整机安装测试使用可丢弃的 Linux `x86_64` 单节点，具备 systemd、`/usr/bin/python3`、免密 SSH 和 sudo。
控制端需有 Python 3、Ansible、jq/yq；通过脚本准备时的条件和步骤见 [README](../../README.md)。
先安装 Docker，再安装依赖它的观测组件。

节点、数据盘和域名只在操作者配置中填写，替换仓库示例值。
为数据、镜像及日志预留空间；当前预检没有内存容量或可用磁盘容量门禁。
HTTP 测试需域名可解析到目标；ACME HTTPS 还需证书验证流量能到达目标和必要的外网访问。

## 本地检查

从仓库根目录执行：

```bash
python3 -m pytest tests -v
bash tools/verify_release.sh
git diff --check
```

这些检查不执行实机部署，不能代替服务、HTTP/HTTPS 或 trace 验收。
本地测试保留配置生成、密钥处理、发布包和镜像状态、trace 失败与续传等行为验证；
Ansible 任务权限、systemd 和服务配置通过实机验收核实，不逐项复制实现字段为断言。

## 实机验收

按 README 配置、下载和安装，在每个组件的 `post_check.yaml` 通过后再验证应用。
默认 HTTP 入口的 `/langfuse/api/public/health` 应返回 200；
Langfuse 后检还会通过 Caddy 写入 OTLP 根/子 span，并经 Public API 读回两者。
HTTPS 启用时必须通过证书和重定向检查，失败不能记作 HTTP 验收成功。

完成安装后，脚本入口不支持再次安装；验证单个组件重入时直接执行，例如：

```bash
ansible-playbook -i ansible/inventory.yaml modules/langfuse/deploy.yaml --skip-tags download
```

同配置重入应保留密钥和数据，不应重启无变化的服务。
运行账号与目录归属按 [Ansible 约定](ansible-conventions.md) 核对，
尤其是既有 root 所有的安装迁移后，服务账号能否读取配置、凭据和初始化状态。
失败后先排查对应组件，修复后重新执行其 playbook；不要通过删除密钥或数据来重试。
TLS 设置变更时重新生成相关库存，并将 Caddy 全局设置与 Langfuse 站点片段一同更新。
容器组件重入前确认本机 Registry 可认证访问，发布后检查运行容器的启动引用为 digest，
而不是仅检查同名标签或本地镜像 ID。

默认 trace 后检复用 `post-check-trace.json`。验证本次新写入时，在目标端运行安装后的
`check_trace.py`，指定新的 `--state-file`；URL、密钥文件路径等参数以
[后检 playbook](../../modules/langfuse/post_check.yaml) 为准。
卸载验证在可丢弃副本中进行，保留必要的数据和 ACME 状态；记录实际验证范围，不把配置检查记成实机通过。
