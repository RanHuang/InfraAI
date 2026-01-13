# InfraAI

## 项目概述
InfraAI是一个专注于AI/ML基础设施自动化部署的工具集，旨在降低Linux系统上AI基础设施部署的复杂度，让开发者能够更专注于AI模型和应用的开发，而不是基础设施的维护工作。项目采用模块化设计，支持按需选择部署组件，帮助用户快速构建完整的机器学习和深度学习开发环境。

## 核心功能与优势
### 🛠️ 自动化部署
- 使用Ansible作为核心自动化工具，结合Shell和Python脚本实现组件的一键部署
- 模块化架构支持灵活选择需要部署的组件
- 自动化下载、配置和安装全流程管理
### 📦 支持的组件
- 基础系统组件 ：系统配置优化、依赖安装
- 容器化技术 ：Docker容器引擎、Containerd
- GPU支持 ：Nvidia GPU驱动、CUDA、GPU容器运行时
- Python环境 ：基础Python 3.12、Miniconda3虚拟环境
- 模型推理引擎：VLLM、Ollama
- 模型服务 ：LLM
- 嵌入与重排 ：Embedding、Reranker
- 向量数据库 ：Qdrant
- 私有仓库 ：Docker Registry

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
| Ansible | 自动化部署工具 | 2.18.7 | https://github.com/ansible/ansible | |
| Python | Python解释器 | 3.12.11 | https://github.com/niess/python-appimage | |
| Registry | Docker私有仓库 | 3.0.0 | https://github.com/distribution/distribution | |
| Docker | Docker容器引擎 | 25.0.5| [Install Docker Engine from binaries](https://docs.docker.com/engine/install/binaries/#install-daemon-and-client-binaries-on-linux) | |
| CUDA | Nvidia GPU驱动、CUDA库 | 12.8.1 | https://developer.nvidia.com/cuda-downloads | |
| Nvidia Container Toolkit | Nvidia GPU容器运行时 | 1.17.8| https://github.com/NVIDIA/nvidia-container-toolkit/releases | |
| Miniconda3 | 轻量级Python环境管理工具 | py312 | https://repo.anaconda.com/miniconda/ | |
| Qdrant | 向量数据库 | v1.16.2 | https://github.com/qdrant/qdrant/releases | https://qdrant.tech/documentation/guides/installation/ | |
| VLLM | vllm镜像 | v0.10.0 | https://github.com/vllm-project/vllm/releases | |
| LLM | 单卡部署的推理、嵌入、排序 大模型| Qwen3-4B、Qwen3-Embedding-4B、Qwen3-Reranker-4B | https://www.modelscope.cn/organization/Qwen | |
| ollama | 本地化大模型推理引擎 | v0.11.3 | https://github.com/ollama/ollama/releases | |
