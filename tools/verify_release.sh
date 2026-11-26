#!/usr/bin/env bash

set -eo pipefail

DEPLOY_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
ProjectName=$(basename "$DEPLOY_ROOT")
DENY_PREFIXES=(
    "${ProjectName}/docs/"
    "${ProjectName}/AGENTS.md"
    "${ProjectName}/.git/"
    "${ProjectName}/tests/"
    "${ProjectName}/.agents/"
    "${ProjectName}/.pytest_cache/"
)

if [ $# -gt 0 ]; then
    package=$1
else
    bash "$DEPLOY_ROOT/package.sh"
    package="$DEPLOY_ROOT/${ProjectName}-latest.tar.gz"
fi

if [ ! -f "$package" ]; then
    echo "[verify] ERROR: package not found: $package" >&2
    exit 1
fi

python3 - "$package" "$ProjectName" <<'PY'
import sys
import tarfile

package, project_name = sys.argv[1:]
project_root = f"{project_name}/"
violations = []

with tarfile.open(package, "r:gz") as archive:
    for member in archive.getmembers():
        name = member.name
        if name != project_name and not name.startswith(project_root):
            violations.append(("release asset outside project root", name))
        if (
            not name
            or name.startswith(("/", "\\"))
            or "\\" in name
            or "//" in name
            or any(part in (".", "..") for part in name.split("/"))
            or any(ord(character) < 32 or ord(character) == 127 for character in name)
        ):
            violations.append(("noncanonical release asset path", name))
        if name in (
            f"{project_root}tools/openwebui/runtime.env",
            f"{project_root}tools/openwebui/deployment.env",
        ):
            violations.append(("Open WebUI instance file in release", name))

for message, name in violations:
    print(f"[verify] ERROR: {message}: {name!r}", file=sys.stderr)

if violations:
    raise SystemExit(1)
PY

entries=$(tar tzf "$package")
violations=0
project_root="${ProjectName}/"
has_project_root=0

while IFS= read -r entry; do
    if [ "$entry" = "$project_root" ]; then
        has_project_root=1
    elif [[ "$entry" != "$project_root"* ]]; then
        echo "[verify] ERROR: release asset outside project root: $entry" >&2
        violations=1
    fi

    if [[ "$entry" == /* || "$entry" == *"//"* || "$entry" =~ (^|/)(\.|\.\.)(/|$) ]]; then
        echo "[verify] ERROR: noncanonical release asset path: $entry" >&2
        violations=1
    fi
done <<< "$entries"

if [ "$has_project_root" -ne 1 ]; then
    echo "[verify] ERROR: release package missing project root: $project_root" >&2
    violations=1
fi

for prefix in "${DENY_PREFIXES[@]}"; do
    if printf '%s\n' "$entries" | grep -Fq "$prefix"; then
        echo "[verify] ERROR: forbidden release asset: $prefix" >&2
        violations=1
    fi
done

if printf '%s\n' "$entries" | grep -Eq '/__pycache/'; then
    echo "[verify] ERROR: forbidden Python cache directory found" >&2
    violations=1
fi

if printf '%s\n' "$entries" | grep -Eq '\.pyc$'; then
    echo "[verify] ERROR: forbidden Python bytecode found" >&2
    violations=1
fi

if printf '%s\n' "$entries" | grep -Eq '\.pyo$'; then
    echo "[verify] ERROR: forbidden optimized Python bytecode found" >&2
    violations=1
fi

if [ "$violations" -ne 0 ]; then
    exit 1
fi

echo "[verify] OK: release package excludes development assets."
