#!/usr/bin/env bash
set -euo pipefail

MODULE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

bash "${MODULE_DIR}/download.sh"
bash "${MODULE_DIR}/pre_check.sh"
bash "${MODULE_DIR}/install.sh"
bash "${MODULE_DIR}/post_check.sh"
