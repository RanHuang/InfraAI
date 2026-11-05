#!/usr/bin/env python3
"""Build the six offline Langfuse runtime artifacts on a networked x86_64 host.

This tool only prepares artifacts. It never connects to a deployment target,
never uploads files, and never edits the repository.
"""

import argparse
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ARCH = "x86_64"
PLATFORM = "linux/amd64"

IMAGE_GROUPS = {
    "postgresql": {
        "version": "17.6",
        "images": ["docker.io/library/postgres:17.6"],
    },
    "minio": {
        "version": "RELEASE.2025-04-22T22-12-26Z",
        "images": ["docker.io/minio/minio:RELEASE.2025-04-22T22-12-26Z"],
    },
    "langfuse": {
        "version": "3.106.0",
        "images": [
            "docker.io/langfuse/langfuse:3.106.0",
            "docker.io/langfuse/langfuse-worker:3.106.0",
        ],
    },
    "caddy": {
        "version": "2.10.2",
        "images": ["docker.io/library/caddy:2.10.2"],
    },
}

NATIVE_GROUPS = {
    "redis": {
        "version": "7.2.6",
        "source": "redis",
        "files": ["redis-server", "redis-cli", "LICENSE", "COPYING"],
        "required": ["redis-server", "redis-cli"],
    },
    "clickhouse": {
        "version": "25.3.6.56",
        "source": "clickhouse",
        "files": ["clickhouse", "LICENSE"],
        "required": ["clickhouse"],
    },
}

DOCKER_FILENAMES = {
    "postgresql": "postgresql-image-{arch}-{version}.tar.gz",
    "minio": "minio-image-{arch}-{version}.tar.gz",
    "langfuse": "langfuse-images-{arch}-{version}.tar.gz",
    "caddy": "caddy-image-{arch}-{version}.tar.gz",
}

NATIVE_FILENAMES = {
    "redis": "redis-server-{arch}-{version}.tar.gz",
    "clickhouse": "clickhouse-{arch}-{version}.tar.gz",
}


def sha256_file(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def absolute_path(value):
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("path must be absolute")
    return path


def run_docker(argv):
    return subprocess.run(argv, check=True, capture_output=True, text=True)


def inspect_image(reference):
    output = subprocess.check_output(
        ["docker", "image", "inspect", reference], text=True
    )
    inspection = json.loads(output)[0]
    if inspection["Os"] != "linux" or inspection["Architecture"] != "amd64":
        raise RuntimeError("artifact_platform_mismatch")
    identity = run_docker(
        ["docker", "run", "--rm", "--pull=never", "--entrypoint", "id", reference]
    ).stdout.strip()
    uid, gid = parse_identity(identity)
    return {
        "reference": reference,
        "image_id": inspection["Id"],
        "repo_digest": (inspection.get("RepoDigests") or [""])[0],
        "uid": uid,
        "gid": gid,
    }


def parse_identity(identity):
    uid = gid = 0
    for part in identity.split():
        if part.startswith("uid="):
            uid = int(part.split("=", 1)[1].split("(")[0])
        elif part.startswith("gid="):
            gid = int(part.split("=", 1)[1].split("(")[0])
    return uid, gid


def save_docker_group(name, output_dir):
    group = IMAGE_GROUPS[name]
    inspections = []
    for reference in group["images"]:
        run_docker(["docker", "pull", "--platform", PLATFORM, reference])
        inspections.append(inspect_image(reference))

    filename = DOCKER_FILENAMES[name].format(
        arch=ARCH, version=group["version"]
    )
    final_path = output_dir / filename
    with tempfile.TemporaryDirectory(dir=str(output_dir)) as temp_dir:
        tar_path = Path(temp_dir) / "images.tar"
        run_docker(
            ["docker", "save", "--output", str(tar_path)]
            + group["images"]
        )
        compress_gzip(tar_path, final_path)
    return {
        "filename": filename,
        "version": group["version"],
        "arch": ARCH,
        "kind": "docker",
        "sha256": sha256_file(final_path),
        "images": inspections,
    }


def compress_gzip(source, destination):
    temporary = destination.with_name(destination.name + ".partial")
    with source.open("rb") as reader, temporary.open("wb") as raw:
        with gzip.GzipFile(filename="", mtime=0, fileobj=raw, mode="wb") as writer:
            shutil.copyfileobj(reader, writer)
        raw.flush()
        os.fsync(raw.fileno())
    os.replace(temporary, destination)


def native_source_dir(native_dir, name):
    return native_dir / NATIVE_GROUPS[name]["source"]


def validate_native_input(native_dir, name):
    group = NATIVE_GROUPS[name]
    source = native_source_dir(native_dir, name)
    if source.is_symlink() or not source.is_dir():
        raise RuntimeError(f"native_{name}_input_missing")
    for required in group["required"]:
        path = source / required
        if path.is_symlink() or not path.is_file():
            raise RuntimeError(f"native_{name}_{required}_missing")
    return source


def save_native_group(name, native_dir, output_dir):
    group = NATIVE_GROUPS[name]
    source = validate_native_input(native_dir, name)
    members = [
        path for path in (source / item for item in group["files"]) if path.is_file()
    ]
    filename = NATIVE_FILENAMES[name].format(
        arch=ARCH, version=group["version"]
    )
    final_path = output_dir / filename
    temporary = final_path.with_name(final_path.name + ".partial")
    with tarfile.open(temporary, "w:gz") as archive:
        for path in members:
            archive.add(path, arcname=path.name)
    os.replace(temporary, final_path)
    return {
        "filename": filename,
        "version": group["version"],
        "arch": ARCH,
        "kind": "native",
        "sha256": sha256_file(final_path),
        "images": [],
    }


def build_artifacts(native_dir, output_dir):
    artifacts = {}
    for name in IMAGE_GROUPS:
        artifacts[name] = save_docker_group(name, output_dir)
    for name in NATIVE_GROUPS:
        artifacts[name] = save_native_group(name, native_dir, output_dir)
    return artifacts


def write_metadata(path, artifacts):
    lines = ["langfuse_artifacts:"]
    for name, entry in artifacts.items():
        lines.append(f"  {name}:")
        for key in ("filename", "version", "arch", "kind", "sha256"):
            lines.append(f"    {key}: {json.dumps(entry[key])}")
        if entry["images"]:
            lines.append("    images:")
            for image in entry["images"]:
                lines.append("      - " + json.dumps(image, sort_keys=True))
        else:
            lines.append("    images: []")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Build offline Langfuse runtime artifacts"
    )
    parser.add_argument("--arch", choices=[ARCH], default=ARCH)
    parser.add_argument("--native-dir", type=absolute_path, required=True)
    parser.add_argument("--output-dir", type=absolute_path, required=True)
    parser.add_argument("--metadata", type=absolute_path, required=True)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    if not args.native_dir.is_dir():
        raise SystemExit("native input directory does not exist")
    if not args.output_dir.parent.is_dir():
        raise SystemExit("output directory parent does not exist")
    args.output_dir.mkdir(exist_ok=True)
    if not args.metadata.parent.is_dir():
        raise SystemExit("metadata parent directory does not exist")
    artifacts = build_artifacts(args.native_dir, args.output_dir)
    write_metadata(args.metadata, artifacts)
    return 0


if __name__ == "__main__":
    sys.exit(main())
