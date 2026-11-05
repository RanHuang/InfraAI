# InfraAI

## 项目概述

InfraAI 的工程演进目标是在 Linux 单节点 CPU 机器上部署 AI Agent 开发需要的基础设施。工程通过 Ansible、Shell 和 Python 脚本管理系统初始化、运行环境和可观测服务的离线部署。

GPU、CUDA、NVIDIA 和本地模型运行时依赖已从仓库移除。本阶段仅保留通用基础设施组件；Langfuse 及其依赖的单节点 CPU 运行时迁移将在后续阶段独立设计和实施。

## 当前工程能力

- 使用 Ansible、Shell 和 Python 脚本编排部署。
- 通过 `modules.list` 选择组件，并支持下载与安装断点续跑。
- 使用 `package.sh` 生成离线部署包。
- 使用 `bash tools/verify_release.sh` 校验发布包不包含开发资产。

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
## 组件清单
| 组件名称 | 组件说明 | 组件版本 | 下载地址 | 说明文档 |
| --- | --- | --- | --- | --- |
| Ansible | 自动化部署工具 | 2.18.7 | https://github.com/ansible/ansible | |
| Python | Python解释器 | 3.12.11 | https://github.com/niess/python-appimage | |
| Registry | Docker私有仓库 | 3.0.0 | https://github.com/distribution/distribution | |
| Docker | Docker容器引擎 | 25.0.5| [Install Docker Engine from binaries](https://docs.docker.com/engine/install/binaries/#install-daemon-and-client-binaries-on-linux) | |
| Qdrant | 向量数据库 | v1.16.2 | https://github.com/qdrant/qdrant/releases | https://qdrant.tech/documentation/guides/installation/ | |
