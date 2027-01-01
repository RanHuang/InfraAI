#!/usr/bin/env bash
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_vars

info "pre check MySQL ${mysql_version} on linux ${mysql_arch}"

[ "$(uname -s)" = "Linux" ] || fatal "MySQL native archive requires Linux"
[ "$(uname -m)" = "${mysql_arch}" ] || fatal "MySQL native archive supports linux ${mysql_arch} only"

archive="${mysql_download_dir}/${mysql_pkg}"
[ -f "${archive}" ] || fatal "missing MySQL native archive: ${archive}"
printf '%s  %s\n' "${mysql_sha256}" "${archive}" | sha256sum -c - >/dev/null 2>&1 \
  || fatal "invalid MySQL native archive checksum: ${archive}"

python3 - "${archive}" <<'PY' || fatal "unsafe MySQL archive paths or links"
import posixpath
import sys
import tarfile

with tarfile.open(sys.argv[1], "r:xz") as archive:
    for member in archive:
        name = posixpath.normpath(member.name)
        if name.startswith("/") or name == ".." or name.startswith("../"):
            raise SystemExit(3)
        if member.issym() or member.islnk():
            if member.linkname.startswith("/"):
                raise SystemExit(4)
            if member.issym():
                target = posixpath.normpath(
                    posixpath.join(posixpath.dirname(name), member.linkname)
                )
            else:
                target = posixpath.normpath(member.linkname)
            if target == ".." or target.startswith("../"):
                raise SystemExit(4)
PY

glibc=$(getconf GNU_LIBC_VERSION 2>/dev/null | awk '{print $2}') || true
[ -n "${glibc}" ] || fatal "cannot determine glibc version"
min_version=$(printf '%s\n%s\n' "${mysql_min_glibc}" "${glibc}" | sort -V | head -n1)
[ "${min_version}" = "${mysql_min_glibc}" ] \
  || fatal "MySQL native archive requires glibc ${mysql_min_glibc} or newer (found ${glibc})"

[ -x /usr/bin/python3 ] || fatal "python3 is required"
[ -d /run/systemd/system ] || fatal "systemd is required"
systemctl --user show-environment >/dev/null 2>&1 || fatal "systemd --user is required"
python3 -c 'import yaml' >/dev/null 2>&1 || fatal "PyYAML is required"

for directory in "${mysql_base_dir}" "${mysql_data_root}"; do
  [ -d "${directory}" ] || fatal "required directory missing: ${directory}"
  [ "$(stat -L -c '%U' "${directory}")" = "$(id -un)" ] \
    || fatal "directory must be owned by $(id -un): ${directory}"
  [ -w "${directory}" ] || fatal "directory is not writable: ${directory}"
done

check_port() {
  python3 - "${mysql_port}" <<'PY'
import socket
import sys

sock = socket.socket()
try:
    sock.bind(("0.0.0.0", int(sys.argv[1])))
except OSError:
    sys.exit(3)
finally:
    sock.close()
PY
}
if ! check_port; then
  systemctl --user is-active --quiet "${mysql_unit}" \
    || fatal "port_conflict: ${mysql_port} is held by another process"
fi

if [ -d "${mysql_data_dir}" ] && [ -n "$(ls -A "${mysql_data_dir}")" ] \
    && [ ! -f "${mysql_data_version_file}" ]; then
  fatal "mysql_unmanaged_data_directory"
fi
if [ -f "${mysql_initialized_file}" ] \
    && { [ ! -d "${mysql_data_dir}" ] || [ -z "$(ls -A "${mysql_data_dir}")" ]; }; then
  fatal "mysql_initialized_data_missing"
fi
if [ -f "${mysql_data_version_file}" ]; then
  [ "$(tr -d '[:space:]' < "${mysql_data_version_file}")" = "${mysql_version}" ] \
    || fatal "unsupported_mysql_data_version"
fi

info "pre check passed"
