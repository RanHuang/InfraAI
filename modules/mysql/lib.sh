#!/usr/bin/env bash
# Shared helpers for the MySQL single-node script deployment (systemd --user, no root).
set -euo pipefail

MYSQL_MODULE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DEPLOY_ROOT=$(cd "${MYSQL_MODULE_DIR}/../.." && pwd)

export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}"

info() { printf '[mysql] %s\n' "$*"; }
fatal() { printf '[mysql] ERROR: %s\n' "$*" >&2; exit 1; }

load_vars() {
  local exports
  exports=$(python3 - "${MYSQL_MODULE_DIR}/vars.yaml" <<'PY'
import shlex
import sys

import yaml

with open(sys.argv[1], encoding="utf-8") as stream:
    data = yaml.safe_load(stream)
for key, value in data.items():
    if isinstance(value, (dict, list)) or value is None:
        raise SystemExit(f"vars.yaml must stay flat: {key}")
    print(f"export {key}={shlex.quote(str(value))}")
PY
)
  eval "${exports}"

  export mysql_download_dir="${mysql_download_dir:-/data00/download/mysql-${mysql_version}-${mysql_arch}}"
  export mysql_config_file="${mysql_config_dir}/my.cnf"
  export mysql_secrets_file="${mysql_config_dir}/secrets.env"
  export mysql_client_template="${mysql_config_dir}/mysql-client.cnf.template"
  export mysql_client_file="${mysql_config_dir}/mysql-client.cnf"
  export mysql_bootstrap_template="${mysql_config_dir}/bootstrap.sql.template"
  export mysql_bootstrap_sql="${mysql_config_dir}/bootstrap.sql"
  export mysql_connection_file="${mysql_config_dir}/connection.env"
  export mysql_data_version_file="${mysql_config_dir}/data-version"
  export mysql_initialized_file="${mysql_config_dir}/initialized"
  export mysql_socket="${mysql_runtime_dir}/mysql.sock"
  export mysql_pid_file="${mysql_runtime_dir}/mysqld.pid"
  export mysql_unit_file="${HOME}/.config/systemd/user/${mysql_unit}"
  mysql_base_dir=$(dirname "${mysql_home}")
  mysql_data_root=$(dirname "${mysql_data_dir}")
  export mysql_base_dir mysql_data_root
}

render_template() {
  # render_template <template> <target> <mode>  -> prints "changed" or "unchanged"
  python3 - "$1" "$2" "$3" <<'PY'
import os
import re
import sys
import uuid
from pathlib import Path

source = Path(sys.argv[1])
target = Path(sys.argv[2])
mode = sys.argv[3]
text = source.read_text(encoding="utf-8")


def replace(match):
    key = match.group(1)
    if key not in os.environ:
        raise SystemExit(f"render_variable_missing: {key}")
    return os.environ[key]


payload = re.sub(r"\{\{\s*([a-z0-9_]+)\s*\}\}", replace, text).encode("utf-8")
if target.exists() and target.read_bytes() == payload:
    print("unchanged")
    raise SystemExit(0)
temporary = target.with_name(f".{target.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
temporary.write_bytes(payload)
os.chmod(temporary, int(mode, 8))
os.replace(temporary, target)
print("changed")
PY
}
