#!/usr/bin/env bash
# set -x
set -euo pipefail

cd $(dirname ${BASH_SOURCE[0]})
SHELL_FOLDER=$(pwd)
DEPLOY_ROOT=$SHELL_FOLDER

source $DEPLOY_ROOT/utils/base.sh

INFO "work dir: $SHELL_FOLDER"
TIMESTAMP=$(date +%Y-%m-%d,%H:%M:%S)

INFO "Start to check and install Python3 \& Ansible environment."
bash $DEPLOY_ROOT/tools/install_python3.sh
INFO "Start to install jq/yq."
bash $DEPLOY_ROOT/tools/install_jq.sh
bash $DEPLOY_ROOT/tools/install_yq.sh


LAST_DATA_DIR=$(yq eval '.dirs[-1]' $DEPLOY_ROOT/conf.yaml)
DOWNLOAD_PACKAGES_DIR=$LAST_DATA_DIR/download
if [ ! -d $DOWNLOAD_PACKAGES_DIR ]; then
    INFO "Create download directory: $DOWNLOAD_PACKAGES_DIR"
    sudo mkdir -pv $DOWNLOAD_PACKAGES_DIR
    sudo chown `id -u`:`id -g` $DOWNLOAD_PACKAGES_DIR
fi

INFO "Modify ansible inventory.yaml"
yq eval '.all.download_dir = "'"$DOWNLOAD_PACKAGES_DIR"'"' -i $DEPLOY_ROOT/ansible/inventory/vars.yaml
yq eval '.all.download_url = "'"$DOWNLOAD_URL"'"' -i $DEPLOY_ROOT/ansible/inventory/vars.yaml
INFO "Show ansible vars"
yq eval '.all' $DEPLOY_ROOT/ansible/inventory/vars.yaml

NOTICE "Prepre to install $(basename $DEPLOY_ROOT) Done!"
