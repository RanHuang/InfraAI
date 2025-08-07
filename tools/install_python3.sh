#!/usr/bin/env bash
##
# 部署Python3 && Ansible 执行环境
## 
# set -x
set -euo pipefail

cd $(dirname ${BASH_SOURCE[0]})
SHELL_FOLDER=$(pwd)
DEPLOY_ROOT=$(cd ../ && pwd)
source $DEPLOY_ROOT/utils/base.sh

ARCH=$(uname -m)
NOTICE "CPU Archicture: $ARCH"

mkdir -pv $DEPLOY_ROOT/packages

if [ $ARCH == "x86_64" ]; then
  python_pkg_name="python-3.12.11-manylinux_2_28-x86_64.tar.gz"
elif [ $ARCH == "aarch64" ]; then
  python_pkg_name="python-3.12.11-manylinux_2_28-aarch64.tar.gz"
else
    ERROR "Unsupported arch $ARCH"
    exit 1
fi

python_dir=${python_pkg_name//.tar.gz/} && echo $python_dir

if [ ! -f $DEPLOY_ROOT/packages/${python_pkg_name} ]; then
  cd $DEPLOY_ROOT/packages
  wget ${DOWNLOAD_URL}/${python_pkg_name} --no-check-certificate
fi

if [ ! -d "$PYTHON_HOME" ] && [ ! -L "$PYTHON_HOME" ];then
  tar -zxf $DEPLOY_ROOT/packages/${python_pkg_name} -C $INFRA_BASE_DIR/
  cd $INFRA_BASE_DIR
  ln -sf $python_dir python3
  ln -sf $python_dir/ python3.12
fi

INFO "Python3 install done!"