#!/usr/bin/env bash
set +u
# 部署账户名称
export DEPLOY_USER=$USER

export INFRA_BASE_DIR=/opt/infra
if [ ! -d "$INFRA_BASE_DIR" ]; then
  sudo mkdir -pv $INFRA_BASE_DIR
  sudo chown $(id -u):$(id -g) $INFRA_BASE_DIR
fi

# Python3 & Ansible 环境
PYTHON_HOME=$INFRA_BASE_DIR/python3
export PATH="$PYTHON_HOME/usr/bin:$PATH"
export PYTHONPATH="${PYTHON_HOME}:."

# 二进制工具路径
export PATH=$HOME/.local/bin:$PATH
if [ -d "$HOME/.local/bin" ]; then
  mkdir -pv $HOME/.local/bin
fi
