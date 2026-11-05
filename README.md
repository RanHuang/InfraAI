# InfraAI

## 项目概述

InfraAI 的工程演进目标是在 Linux 单节点 CPU 机器上部署 AI Agent 开发需要的基础设施。工程通过 Ansible、Shell 和 Python 脚本管理系统初始化、运行环境和可观测服务的离线部署。

GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除。本阶段交付单节点 CPU 观测基础设施：PostgreSQL、Redis、ClickHouse、MinIO、Caddy 作为独立通用组件，Langfuse Web/Worker 作为应用组件组合使用，默认部署在 `/langfuse` 子路径，入口默认 HTTP、可选 ACME HTTPS。Agent 应用与模型推理仍属于后续阶段。

## 当前工程能力

- 使用 Ansible、Shell 和 Python 脚本编排部署。
- 通过 `modules.list` 选择组件，并支持下载与安装断点续跑。
- 使用 `package.sh` 生成离线部署包。
- 使用 `bash tools/verify_release.sh` 校验发布包不包含开发资产。
- PostgreSQL、Redis、ClickHouse、MinIO、Caddy 是可独立部署和复用的通用组件；Langfuse 只部署 Web/Worker，并通过 `connection.env` 契约消费依赖。
- 安装阶段只使用已校验的本地制品，不联网拉取镜像、不使用 Docker Compose。
- 目标端首次生成并复用权限受限的 `secrets.env`，秘密不进入源码、库存、发布包或控制端输出。
- 默认提供 HTTP 入口；`caddy_tls_enabled: true` 时使用 ACME 申请证书，失败明确报错且不回退 HTTP。

## 使用说明
### 前置条件
1. 具有sudo免密权限的部署用户
2. 部署账号配置ssh免密登录
```bash
# 部署控制节点创建ecdsa类型秘钥
ssh-keygen -t ecdsa -f ~/.ssh/id_ecdsa -N ""
# 追加公钥到所有节点的authorized_keys
cat ~/.ssh/id_ecdsa.pub >> ~/.ssh/authorized_keys
```
### 工程打包
```bash
bash package.sh
```
### 部署步骤
```bash
cd $HOME
# 解压
tar zxf InfraAI-latest.tar.gz

cd ~/InfraAI
# 设置下载地址
cat utils/base.sh | grep -i DOWNLOAD_URL
# 配置部署参数
vim conf.yaml
# 选择部署的组件
vim modules.list

# 配置Ansible执行环境
bash prepare.sh

# 配置组件部署参数
bash configure.sh

# 下载组件部署包
bash download.sh

# 执行部署
bash install.sh

# 检查进程状态
# find ./modules/ -name '*.service' | awk -F'/' '{print $NF}' | xargs -I {} systemctl status {}
```
### 补充说明
1. python_base: 基础Python环境，主要包含Ansible工具，用于执行部署
```bash
export PATH=/opt/infra/python3/usr/bin:$PATH
ansible --version
```

### Langfuse 观测运行时

运行时由六个独立组件组成，建议按以下顺序部署：

```text
base -> docker -> postgresql -> redis -> clickhouse -> minio -> caddy -> langfuse
```

1. 在 `conf.yaml` 中填写 `langfuse.domain`（不要带 scheme 或端口），并按需调整 `http_port`、`https_port`、`tls_enabled`。Langfuse 组件必须且只能有一个节点；`configure.py -c langfuse` 会把入口端口同步到 `caddy_http_port`、`caddy_https_port`、`caddy_tls_enabled`。
2. 所有制品来自 `{{ download_url }}/`，内部部署机使用
   `https://auto-deploy.tos-cn-beijing.ivolces.com/infra/`，非火山引擎主机使用
   `https://auto-deploy.tos-cn-beijing.volces.com/infra/`。制品版本和 SHA-256 见各组件 `vars.yaml` 与知识卡。
3. 直接按组件执行（不修改 `modules.list`）：
```bash
PYTHONPATH=. python3 config/configure.py -c base
PYTHONPATH=. python3 config/configure.py -c docker
PYTHONPATH=. python3 config/configure.py -c postgresql
PYTHONPATH=. python3 config/configure.py -c redis
PYTHONPATH=. python3 config/configure.py -c clickhouse
PYTHONPATH=. python3 config/configure.py -c minio
PYTHONPATH=. python3 config/configure.py -c caddy
PYTHONPATH=. python3 config/configure.py -c langfuse
python3 ansible/gen.py inventory
for component in postgresql redis clickhouse minio caddy langfuse; do
  ansible-playbook -i ansible/inventory.yaml "modules/$component/download.yaml"
  ansible-playbook -i ansible/inventory.yaml "modules/$component/deploy.yaml" --skip-tags download
done
```
4. Langfuse 固定使用 `/langfuse` 子路径；Caddy 组件通过 `{{ base_deploy_dir }}/caddy/sites.d/*.caddy` 加载各组件发布的站点片段。知识卡位于 `docs/components/`，本期不部署 Agent 应用或模型推理。

## 组件清单
| 组件名称 | 组件说明 | 组件版本 | 下载地址 | 说明文档 |
| --- | --- | --- | --- | --- |
| Ansible | 自动化部署工具 | 2.18.7 | https://github.com/ansible/ansible | |
| Python | Python解释器 | 3.12.11 | https://github.com/niess/python-appimage | |
| Registry | Docker私有仓库 | 3.0.0 | https://github.com/distribution/distribution | |
| Docker | Docker容器引擎 | 25.0.5| [Install Docker Engine from binaries](https://docs.docker.com/engine/install/binaries/#install-daemon-and-client-binaries-on-linux) | |
| Qdrant | 向量数据库 | v1.16.2 | https://github.com/qdrant/qdrant/releases | https://qdrant.tech/documentation/guides/installation/ |
| PostgreSQL | 通用关系数据库 | 16.15 | https://hub.docker.com/_/postgres | docs/components/postgresql/postgresql.md |
| Redis | 通用缓存/队列 | 8.10.2 | https://redis.io/downloads/ | docs/components/redis/redis.md |
| ClickHouse | 通用列式数据库 | 26.4.5.143 | https://clickhouse.com/ | docs/components/clickhouse/clickhouse.md |
| MinIO | 通用对象存储 | RELEASE.2025-09-07T16-13-09Z | https://min.io/ | docs/components/minio/minio.md |
| Caddy | 通用 HTTP/HTTPS 入口 | 2.10.2 | https://caddyserver.com/ | docs/components/caddy/caddy.md |
| Langfuse | 观测应用（Web/Worker） | 4.72.0 | https://github.com/langfuse/langfuse | docs/components/langfuse/langfuse.md | |
