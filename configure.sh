#!/usr/bin/env bash
# set -x
set -euo pipefail

cd $(dirname ${BASH_SOURCE[0]})
SHELL_FOLDER=$(pwd)
DEPLOY_ROOT=$SHELL_FOLDER
source $DEPLOY_ROOT/utils/base.sh

INFO "Work directory: $SHELL_FOLDER"
TIMESTAMP=$(date +%Y-%m-%d,%H:%M:%S)

INFO "Execute [python3 configure.py] to configure ansible hosts and vars."
cd $DEPLOY_ROOT
components=$(cat $DEPLOY_ROOT/modules.list | grep -v '^\s*$' | grep -v '^#')
for component in $components; do 
    python3 config/configure.py -c $component
done

INFO "Start to generate ansible inventory.yaml"
cd $DEPLOY_ROOT/ansible/
INFO "Execute [python3 gen.py inventory]"
python3 gen.py inventory

INFO "Configure Ansible."
bash $DEPLOY_ROOT/ansible/config_ansible_cfg.sh

TIMESTAMP=$(date +%Y-%m-%d,%H:%M:%S)
NOTICE "Configure Done!"
