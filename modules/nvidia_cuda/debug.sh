#!/usr/bin/env bash
# set -x
set -euo pipefail
cd $(dirname ${BASH_SOURCE[0]})

# gpu
lspci  | grep -i nvidia

# kernel module
lsmod | grep nouveau

# gcc
sudo yum install -y gcc
which cc 
ls -alh /usr/bin/cc
gcc -v

# kernel source
uname -r
rpm -qa | grep kernel
ls /lib/modules/

sudo yum install -y kernel-devel kernel-headers