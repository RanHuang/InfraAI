#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_vars

if [ "${MYSQL_ENABLE_UNINSTALL:-0}" != "1" ]; then
  info "uninstall is disabled; set MYSQL_ENABLE_UNINSTALL=1 to remove ${mysql_unit} and ${mysql_home}"
  exit 0
fi

systemctl --user disable --now "${mysql_unit}" >/dev/null 2>&1 || true
rm -f "${mysql_unit_file}"
if [ -L "${mysql_home}" ]; then
  rm -f "${mysql_home}"
fi
systemctl --user daemon-reload || true
info "removed ${mysql_unit} and ${mysql_home}; version, data and configuration are kept"
