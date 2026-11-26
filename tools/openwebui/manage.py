#!/usr/bin/env python3
"""Prepare one Open WebUI instance and manage stopped, checksummed snapshots."""
import argparse
from datetime import datetime, timezone
import getpass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import secrets
import shutil
import subprocess
import sys

CONFIG_FILES = ("compose.yaml", "release.env", "deployment.env", "runtime.env")


def read_env(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Configuration must be a regular file")
    values = {}
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        name, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]*", name):
            raise ValueError("Invalid environment file syntax")
        if name in values or value.startswith(("'", '"')):
            raise ValueError("Duplicate or quoted environment value")
        values[name] = value
    return values


def settings(app):
    config = read_env(app / "deployment.env")
    if set(config) != {"DATA_ROOT", "PROJECT_NAME", "HOST_PORT", "WEBUI_URL", "DEFAULT_MODELS"}:
        raise ValueError("deployment.env must contain the example's five settings")
    if any("$" in value or any(c.isspace() for c in value) for value in config.values()):
        raise ValueError("Deployment settings cannot contain whitespace or shell expansion")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", config["PROJECT_NAME"]):
        raise ValueError("Invalid Compose project name")
    if not config["HOST_PORT"].isdigit() or not 1 <= int(config["HOST_PORT"]) <= 65535:
        raise ValueError("Invalid host port")
    if not re.fullmatch(r"http://(127\.0\.0\.1|localhost)(:[0-9]+)?", config["WEBUI_URL"]):
        raise ValueError("WEBUI_URL must be the local HTTP browser origin")
    raw_root = Path(config["DATA_ROOT"])
    if not raw_root.is_absolute() or not raw_root.is_dir() or raw_root.is_symlink():
        raise ValueError("DATA_ROOT must be an existing absolute directory")
    root = raw_root.resolve()
    if root != raw_root or root == app or root in app.parents or app in root.parents:
        raise ValueError("DATA_ROOT must be canonical and separate from deployment files")
    if root.stat().st_uid != os.getuid() or not os.access(root, os.W_OK | os.X_OK):
        raise ValueError("DATA_ROOT must be owned by this account and writable")
    return config, root / "openwebui"


def validate_runtime(path):
    values = read_env(path)
    if set(values) != {"OPENAI_API_KEYS", "WEBUI_SECRET_KEY"}:
        raise ValueError("runtime.env must contain API and application secrets")
    validate_key(values["OPENAI_API_KEYS"])
    if len(values["WEBUI_SECRET_KEY"]) < 32:
        raise ValueError("Application secret is missing or too short")
    validate_key(values["WEBUI_SECRET_KEY"])
    return values


def validate_key(value):
    if not value or any(c.isspace() or not c.isprintable() for c in value):
        raise ValueError("Invalid secret format")


def private_directory(path):
    if path.is_symlink() or (path.exists() and (
        not path.is_dir() or path.stat().st_uid != os.getuid()
    )):
        raise ValueError("Instance directory must be owned by this account")
    path.mkdir(mode=0o700, exist_ok=True)
    path.chmod(0o700)


def prepare(app, api_key=None):
    app = Path(app).resolve()
    _, instance = settings(app)
    runtime = app / "runtime.env"
    if runtime.exists() or runtime.is_symlink():
        values = validate_runtime(runtime)
        if api_key is not None and api_key != values["OPENAI_API_KEYS"]:
            raise ValueError("Existing API key differs; rotate it explicitly in runtime.env")
    else:
        data = instance / "data"
        if data.exists() and (data.is_symlink() or any(data.iterdir())):
            raise ValueError("Existing data requires its original runtime.env; refusing new secrets")
        if api_key is None:
            raise ValueError("First prepare requires an OpenRouter API key")
        validate_key(api_key)
    private_directory(app)
    private_directory(instance)
    # Existing application data may be root-owned by Docker. Do not chmod its contents.
    data = instance / "data"
    if data.is_symlink() or (data.exists() and not data.is_dir()):
        raise ValueError("Data path must be a real directory")
    data.mkdir(mode=0o700, exist_ok=True)
    private_directory(instance / "backups")
    if not runtime.exists():
        fd = os.open(runtime, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as stream:
            stream.write(f"OPENAI_API_KEYS={api_key}\nWEBUI_SECRET_KEY={secrets.token_hex(32)}\n")
    runtime.chmod(0o600)
    (app / "deployment.env").chmod(0o600)
    return instance


def compose(app, args):
    result = subprocess.run(
        ["docker", "compose", "--env-file", "release.env",
         "--env-file", "deployment.env", *args],
        cwd=app, capture_output=True, text=True,
    )
    if result.returncode:
        # Do not echo Docker output: validation errors may contain expanded secrets.
        raise RuntimeError(f"Docker Compose {args[0]} failed (exit {result.returncode})")
    return result.stdout


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot_files(snapshot):
    files = {}
    for path in sorted(snapshot.rglob("*")):
        if path.is_symlink():
            raise ValueError("Snapshot cannot contain symbolic links")
        if path.is_dir():
            continue
        if not path.is_file():
            raise ValueError("Snapshot contains a nonregular file")
        relative = path.relative_to(snapshot).as_posix()
        if relative != "manifest.json":
            files[relative] = file_hash(path)
    return files


def verify_backup(snapshot):
    snapshot = Path(snapshot).absolute()
    if snapshot.is_symlink() or not snapshot.is_dir() or snapshot.resolve() != snapshot:
        raise ValueError("Snapshot must be a canonical directory")
    manifest_path = snapshot / "manifest.json"
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise ValueError("Snapshot has no regular manifest")
    try:
        manifest = json.loads(manifest_path.read_text())
    except (ValueError, UnicodeError):
        raise ValueError("Invalid snapshot manifest") from None
    if not isinstance(manifest, dict) or manifest.get("format") != 1:
        raise ValueError("Unsupported snapshot manifest")
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("Snapshot has no file inventory")
    for name, digest in files.items():
        if (not isinstance(name, str) or not name
                or PurePosixPath(name).is_absolute()
                or any(p in ("", ".", "..") for p in name.split("/"))
                or "\\" in name or any(ord(c) < 32 for c in name)
                or not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise ValueError("Unsafe snapshot inventory")
    required = {f"config/{name}" for name in CONFIG_FILES} | {"data/webui.db"}
    if not required.issubset(files):
        raise ValueError("Snapshot is missing database or configuration")
    if snapshot_files(snapshot) != files:
        raise ValueError("Snapshot inventory or SHA-256 mismatch")
    config = read_env(snapshot / "config" / "deployment.env")
    if (manifest.get("project") != config.get("PROJECT_NAME")
            or manifest.get("data_root") != config.get("DATA_ROOT")):
        raise ValueError("Snapshot target metadata mismatch")
    validate_runtime(snapshot / "config" / "runtime.env")
    return manifest


def unique_suffix():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)


def backup(app):
    app = Path(app).resolve()
    config, instance = settings(app)
    validate_runtime(app / "runtime.env")
    if not compose(app, ["ps", "--status", "running", "--quiet", "openwebui"]).strip():
        raise ValueError("Backup requires a running Open WebUI container")
    private_directory(instance)
    private_directory(instance / "backups")
    snapshot = instance / "backups" / unique_suffix()
    private_directory(snapshot)
    private_directory(snapshot / "config")
    private_directory(snapshot / "data")
    compose(app, ["stop", "openwebui"])
    try:
        compose(app, ["cp", "openwebui:/app/backend/data/.", str(snapshot / "data")])
        for name in CONFIG_FILES:
            source = app / name
            if source.is_symlink() or not source.is_file():
                raise ValueError("Deployment configuration must be regular files")
            shutil.copyfile(source, snapshot / "config" / name)
        for path in snapshot.rglob("*"):
            if path.is_symlink():
                raise ValueError("Snapshot cannot contain symbolic links")
            path.chmod(0o700 if path.is_dir() else 0o600)
        files = snapshot_files(snapshot)
        if "data/webui.db" not in files:
            raise ValueError("No initialized database to back up")
        manifest = {
            "format": 1, "project": config["PROJECT_NAME"],
            "data_root": config["DATA_ROOT"], "files": files,
        }
        manifest_path = snapshot / "manifest.json"
        with manifest_path.open("x") as stream:
            json.dump(manifest, stream, ensure_ascii=False, indent=2)
        manifest_path.chmod(0o600)
        verify_backup(snapshot)
    finally:
        compose(app, ["start", "openwebui"])
    return snapshot


def restore(app, snapshot):
    app = Path(app).resolve()
    snapshot = Path(snapshot).absolute()
    manifest = verify_backup(snapshot)
    config, instance = settings(app)
    if (manifest["project"] != config["PROJECT_NAME"]
            or manifest["data_root"] != config["DATA_ROOT"]):
        raise ValueError("Restore target differs; this command supports same-target restore only")
    data = instance / "data"
    if data in snapshot.parents or snapshot == data:
        raise ValueError("Snapshot must be outside the live data directory")
    if data.is_symlink() or not data.is_dir():
        raise ValueError("Restore requires an existing real data directory")
    private_directory(instance)
    quarantine = instance / ("data-before-restore-" + unique_suffix())
    config_quarantine = instance / ("config-before-restore-" + unique_suffix())
    private_directory(config_quarantine)
    for name in CONFIG_FILES:
        source = app / name
        if source.is_symlink() or not source.is_file():
            raise ValueError("Current configuration must be regular files")
        shutil.copyfile(source, config_quarantine / name)
        (config_quarantine / name).chmod(0o600)
    compose(app, ["down"])
    data.rename(quarantine)
    data.mkdir(mode=0o700)
    for name in CONFIG_FILES:
        shutil.copyfile(snapshot / "config" / name, app / name)
        (app / name).chmod(0o600)
    # On failure leave both old data and config quarantined, and the service stopped.
    # Do not automatically restart against partially restored data.
    compose(app, ["create", "openwebui"])
    compose(app, ["cp", str(snapshot / "data") + "/.", "openwebui:/app/backend/data"])
    compose(app, ["start", "openwebui"])
    return quarantine


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("prepare", help="Validate directories and create/reuse private runtime.env")
    sub.add_parser("backup", help="Stop, copy data and configuration, hash, then start")
    for command in ("verify-backup", "restore"):
        sub.add_parser(command).add_argument("snapshot", type=Path)
    args = parser.parse_args()
    app = Path(__file__).resolve().parent
    try:
        if args.command == "prepare":
            key = None if (app / "runtime.env").exists() else getpass.getpass("OpenRouter API key: ")
            result = prepare(app, key)
        elif args.command == "backup":
            result = backup(app)
        elif args.command == "verify-backup":
            verify_backup(args.snapshot)
            result = "Snapshot verified; no database query performed"
        else:
            result = restore(app, args.snapshot)
        print(result)
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
