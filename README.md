# InfraAI

## 介绍
1. 本项目用于在Linux系统上自动部署Docker、Nvidia GPU驱动、Miniconda、MachingLearning开发环境等基础设施
2. 本项目使用Ansible作为自动化部署工具，结合shell和Python脚本实现基础组件的自动化部署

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
2. python_conda: 部署miniconda3，默认创建一个Python3.12虚拟环境并且安装适配Cuda版本的Pytorch；用于机器学习开发创建Python虚拟环境
3. python_base和python_conda不能同时部署，否则向~/.bashrc中添加的Python环境变量可能会导致Conda环境默认无法识别

## 组件清单
| 组件名称 | 组件说明 | 组件版本 | 下载地址 | 说明文档 |
| --- | --- | --- | --- | --- |
| Ansible | 自动化部署工具 | 2.16 | https://github.com/ansible/ansible | |
| Python | Python解释器 | 3.12.11 | https://github.com/niess/python-appimage | |
| Registry | Docker私有仓库 | 3.0.0 | https://github.com/distribution/distribution | |
| Docker | Docker容器引擎 | 25.0.5| [Install Docker Engine from binaries](https://docs.docker.com/engine/install/binaries/#install-daemon-and-client-binaries-on-linux) | |
| Miniconda3 | 轻量级Python环境管理工具 | py312 | https://repo.anaconda.com/miniconda/ | |
| Qdrant | 向量数据库 | v1.16.2 | https://github.com/qdrant/qdrant/releases | https://qdrant.tech/documentation/guides/installation/ |
| VLLM | vllm镜像 | v0.10.0 | https://github.com/vllm-project/vllm/releases | |
| ollama | 本地化大模型推理引擎 | v0.11.3 | https://github.com/ollama/ollama/releases | |
