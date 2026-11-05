#!/usr/bin/env bash
set +u

cd $(dirname ${BASH_SOURCE[0]})
DEPLOY_ROOT=$(cd ../ && pwd)

# 部署工具根目录
BASE_DIR=$DEPLOY_ROOT

BASE_INVENTORY=$BASE_DIR/ansible/inventory.yaml

source $BASE_DIR/utils/env.sh
source $BASE_DIR/utils/log.sh

# 部署包下载地址
DOWNLOAD_URL="https://auto-deploy.tos-cn-beijing.ivolces.com/infra"
