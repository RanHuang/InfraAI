#!/usr/bin/env bash
# set -x
set -euo pipefail

cd $(dirname ${BASH_SOURCE[0]})
SHELL_FOLDER=$(pwd)
DEPLOY_ROOT=$(cd ../ && pwd)
source $DEPLOY_ROOT/utils/base.sh

ARCH=$(uname -m)
if [ $ARCH == "x86_64" ]; then
  yq_pkg=yq_linux_amd64
elif [ $ARCH == "aarch64" ]; then
  yq_pkg=yq_linux_arm64
else
    ERROR "Unsupported arch $ARCH"
    exit 1
fi

if [ ! -f ~/.local/bin/yq ]; then
  mkdir -p ~/.local/bin
  mkdir -pv $DEPLOY_ROOT/packages
  cd $DEPLOY_ROOT/packages
  rm -f $yq_pkg && wget $DOWNLOAD_URL/$yq_pkg --no-check-certificate
  cp -f $yq_pkg ~/.local/bin/yq
  chmod +x ~/.local/bin/yq
fi

INFO "yq install done!"