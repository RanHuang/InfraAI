#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_vars

active=""
for _ in $(seq 1 20); do
  active=$(systemctl --user is-active "${mysql_unit}" 2>/dev/null || true)
  [ "${active}" = "active" ] && break
  sleep 3
done
[ "${active}" = "active" ] || fatal "mysql unit is not active: ${active}"

enabled=$(systemctl --user is-enabled "${mysql_unit}" 2>/dev/null || true)
[ "${enabled}" = "enabled" ] || fatal "mysql unit is not enabled: ${enabled}"

ready=0
for _ in $(seq 1 20); do
  if "${mysql_home}/bin/mysqladmin" --defaults-extra-file="${mysql_client_file}" \
      --host=127.0.0.1 --port="${mysql_port}" --protocol=TCP ping >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 3
done
[ "${ready}" = 1 ] || fatal "mysql does not accept authenticated TCP connections"

result=$("${mysql_home}/bin/mysql" --defaults-extra-file="${mysql_client_file}" \
  --host=127.0.0.1 --port="${mysql_port}" --protocol=TCP \
  --batch --skip-column-names --execute \
  "SELECT IF(VERSION() LIKE '${mysql_version}%',1,0), 1, IF(@@bind_address='${mysql_bind_address}',1,0), @@port")
expected=$(printf '1\t1\t1\t%s' "${mysql_port}")
[ "${result}" = "${expected}" ] || fatal "mysql_version_bind_or_query_failed: ${result}"

remote_root=$("${mysql_home}/bin/mysql" --defaults-extra-file="${mysql_client_file}" \
  --host=127.0.0.1 --port="${mysql_port}" --protocol=TCP \
  --batch --skip-column-names --execute \
  "SELECT COUNT(*) FROM mysql.user WHERE User='${mysql_root_user}' AND Host <> 'localhost'")
[ "${remote_root}" = "0" ] || fatal "mysql root account must stay localhost-only"

listeners=$(ss -lnt)
case "${listeners}" in
  *":${mysql_port} "*) ;;
  *) fatal "mysql is not listening on ${mysql_port}" ;;
esac
case "${listeners}" in
  *":33060 "*) fatal "mysqlx must stay disabled (port 33060 is listening)" ;;
esac

info "post check passed: MySQL ${mysql_version} on ${mysql_bind_address}:${mysql_port}"
