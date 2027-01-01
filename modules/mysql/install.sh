#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_vars

info "install MySQL ${mysql_version}"

install -d -m 0700 "${mysql_config_dir}" "${mysql_data_dir}" "${mysql_runtime_dir}"
install -d -m 0755 "$(dirname "${mysql_unit_file}")"

if [ ! -x "${mysql_deploy_dir}/bin/mysqld" ]; then
  info "extract ${mysql_pkg} into ${mysql_base_dir}"
  tar -xJf "${mysql_download_dir}/${mysql_pkg}" -C "${mysql_base_dir}"
fi
[ -x "${mysql_deploy_dir}/bin/mysqld" ] || fatal "archive did not create ${mysql_deploy_dir}"
ln -sfn "${mysql_deploy_dir}" "${mysql_home}"

version_output=$("${mysql_home}/bin/mysqld" --no-defaults --version 2>&1)
case "${version_output}" in
  *"${mysql_version}"*) info "server binary: ${version_output}" ;;
  *) fatal "unexpected mysqld version: ${version_output}" ;;
esac
for binary in "${mysql_home}/bin/mysqld" "${mysql_home}/bin/mysql"; do
  ldd_output=$(ldd "${binary}" 2>&1 || true)
  case "${ldd_output}" in
    *"not found"*) fatal "unresolved shared libraries: ${binary}" ;;
  esac
done

info "install target-side helpers"
for helper in generate_secrets.py render_file.py; do
  cp -f "${DEPLOY_ROOT}/utils/target/${helper}" "${mysql_config_dir}/${helper}"
  chmod 0700 "${mysql_config_dir}/${helper}"
done

python3 "${mysql_config_dir}/generate_secrets.py" "${mysql_secrets_file}" --profile database
python3 "${mysql_config_dir}/generate_secrets.py" "${mysql_secrets_file}" --profile database --validate

render_template "${MYSQL_MODULE_DIR}/template/client.cnf.tpl" "${mysql_client_template}" 0600 >/dev/null
python3 "${mysql_config_dir}/render_file.py" \
  --mode template \
  --template "${mysql_client_template}" \
  --secrets "${mysql_secrets_file}" \
  --output "${mysql_client_file}" \
  __TARGET_DATABASE_ROOT_PASSWORD__=@DATABASE_ROOT_PASSWORD >/dev/null

python3 "${mysql_config_dir}/render_file.py" \
  --secrets "${mysql_secrets_file}" \
  --output "${mysql_connection_file}" \
  MYSQL_HOST=127.0.0.1 \
  "MYSQL_PORT=${mysql_port}" \
  MYSQL_ROOT_USER=@DATABASE_ROOT_USER \
  MYSQL_ROOT_PASSWORD=@DATABASE_ROOT_PASSWORD \
  "MYSQL_ADMIN_DATABASE=${mysql_admin_database}" \
  "MYSQL_SOCKET=${mysql_socket}" >/dev/null

if [ ! -f "${mysql_initialized_file}" ]; then
  info "bootstrap MySQL"
  if [ ! -f "${mysql_data_version_file}" ]; then
    if [ -d "${mysql_data_dir}" ] && [ -n "$(ls -A "${mysql_data_dir}")" ]; then
      fatal "mysql_unmanaged_data_directory"
    fi
    printf '%s\n' "${mysql_version}" > "${mysql_data_version_file}"
    chmod 0600 "${mysql_data_version_file}"
  fi

  export mysql_extra="skip-networking"
  render_template "${MYSQL_MODULE_DIR}/template/my.cnf.tpl" "${mysql_config_file}" 0600 >/dev/null
  render_template "${MYSQL_MODULE_DIR}/template/mysqld.service.tpl" "${mysql_unit_file}" 0644 >/dev/null

  systemctl --user daemon-reload
  systemctl --user enable "${mysql_unit}"

  if [ ! -d "${mysql_data_dir}/mysql" ]; then
    "${mysql_home}/bin/mysqld" --defaults-file="${mysql_config_file}" --initialize-insecure
  fi

  systemctl --user restart "${mysql_unit}"

  ready=0
  for _ in $(seq 1 60); do
    if "${mysql_home}/bin/mysqladmin" --no-defaults --protocol=SOCKET \
        --socket="${mysql_socket}" -u "${mysql_root_user}" ping >/dev/null 2>&1; then
      ready=1
      break
    fi
    sleep 2
  done
  [ "${ready}" = 1 ] || fatal "bootstrap socket not ready"

  render_template "${MYSQL_MODULE_DIR}/template/bootstrap.sql.tpl" "${mysql_bootstrap_template}" 0600 >/dev/null
  python3 "${mysql_config_dir}/render_file.py" \
    --mode template \
    --template "${mysql_bootstrap_template}" \
    --secrets "${mysql_secrets_file}" \
    --output "${mysql_bootstrap_sql}" \
    __TARGET_DATABASE_ROOT_PASSWORD__=@DATABASE_ROOT_PASSWORD >/dev/null
  "${mysql_home}/bin/mysql" --no-defaults --protocol=SOCKET --socket="${mysql_socket}" \
    -u "${mysql_root_user}" --database=mysql < "${mysql_bootstrap_sql}"

  printf '%s\n' "${mysql_version}" > "${mysql_initialized_file}"
  chmod 0600 "${mysql_initialized_file}"
  rm -f "${mysql_bootstrap_template}" "${mysql_bootstrap_sql}"
fi

export mysql_extra=""
config_changed=$(render_template "${MYSQL_MODULE_DIR}/template/my.cnf.tpl" "${mysql_config_file}" 0600)
unit_changed=$(render_template "${MYSQL_MODULE_DIR}/template/mysqld.service.tpl" "${mysql_unit_file}" 0644)

systemctl --user daemon-reload
systemctl --user enable "${mysql_unit}" >/dev/null 2>&1 || true
if [ "${config_changed}" = "changed" ] || [ "${unit_changed}" = "changed" ]; then
  systemctl --user restart "${mysql_unit}"
elif ! systemctl --user is-active --quiet "${mysql_unit}"; then
  systemctl --user start "${mysql_unit}"
fi

ready=0
for _ in $(seq 1 60); do
  if "${mysql_home}/bin/mysql" --defaults-extra-file="${mysql_client_file}" \
      --host=127.0.0.1 --port="${mysql_port}" --protocol=TCP \
      --batch --skip-column-names --execute "SELECT 1" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 2
done
if [ "${ready}" != 1 ]; then
  journalctl --user -u "${mysql_unit}" -n 30 --no-pager >&2 || true
  fatal "authenticated TCP connection not ready"
fi

info "MySQL ${mysql_version} installed: data=${mysql_data_dir} socket=${mysql_socket} port=${mysql_port} connection=${mysql_connection_file}"
