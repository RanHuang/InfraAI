#!/usr/bin/env bash
# Download the pinned MySQL native archive on a host with outbound access.
set -euo pipefail

source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
load_vars

url="${MYSQL_DOWNLOAD_URL:-https://auto-deploy.tos-cn-beijing.volces.com/infra}/${mysql_pkg}"
dest_dir="${1:-${mysql_download_dir}}"
dest="${dest_dir}/${mysql_pkg}"

if [ -f "${dest}" ] && printf '%s  %s\n' "${mysql_sha256}" "${dest}" | sha256sum -c - >/dev/null 2>&1; then
  info "archive already downloaded and verified: ${dest}"
  exit 0
fi

mkdir -p "${dest_dir}"
info "download ${url}"
curl -fsSL --retry 3 -o "${dest}.part" "${url}"
printf '%s  %s\n' "${mysql_sha256}" "${dest}.part" | sha256sum -c -
mv -f "${dest}.part" "${dest}"
info "archive verified: ${dest}"
