#!/usr/bin/env bash
set -euo pipefail

fatal() {
  printf '[mysql-libaio] ERROR: %s\n' "$*" >&2
  exit 1
}

[ "$#" -eq 2 ] || fatal "usage: install_libaio_offline.sh <package> <sha256>"
[ "$(id -u)" -eq 0 ] || fatal "root privileges are required"

package=$1
expected_sha256=$2
[ -f "${package}" ] || fatal "missing offline package: ${package}"
command -v sha256sum >/dev/null 2>&1 || fatal "sha256sum is required"
printf '%s  %s\n' "${expected_sha256}" "${package}" | sha256sum -c - >/dev/null \
  || fatal "offline package checksum mismatch"

case "${package}" in
  *.deb)
    command -v dpkg >/dev/null 2>&1 || fatal "dpkg is required for ${package}"
    dpkg -i "${package}"
    ;;
  *.rpm)
    if command -v dnf >/dev/null 2>&1; then
      dnf -y --disablerepo='*' install "${package}"
    elif command -v yum >/dev/null 2>&1; then
      yum -y --disablerepo='*' install "${package}"
    elif command -v rpm >/dev/null 2>&1; then
      rpm -Uvh "${package}"
    else
      fatal "dnf, yum or rpm is required for ${package}"
    fi
    ;;
  *)
    fatal "unsupported offline package format: ${package}"
    ;;
esac
