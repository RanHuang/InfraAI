#!/usr/bin/env python3
"""Stage checksummed static files and atomically activate or roll back a website."""
import argparse
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sys

DATA_ROOT = Path("/data00")
REQUIRED = {"index.html", "404.html", "notes/index.html",
            "about/index.html", "site-info/index.html"}
EXTENSIONS = {".html", ".css", ".js", ".xml", ".txt", ".json", ".svg",
              ".png", ".jpg", ".jpeg", ".webp", ".ico", ".woff", ".woff2"}


def safe_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", value):
        raise ValueError("Invalid release or website identifier")
    return value


def directory(path, mode):
    if path.is_symlink() or (path.exists() and (
            not path.is_dir() or path.stat().st_uid != os.getuid())):
        raise ValueError("Directory must be real and owned by this account")
    path.mkdir(mode=mode, exist_ok=True)
    path.chmod(mode)


def website_root(value, create=False):
    root = Path(value)
    storage = DATA_ROOT
    if (not storage.is_dir() or storage.is_symlink() or storage.resolve() != storage
            or storage.stat().st_uid != os.getuid()
            or not os.access(storage, os.W_OK | os.X_OK)):
        raise ValueError("Existing data root must be canonical, owned and writable")
    if not root.is_absolute() or root.parent != storage or root.resolve() != root:
        raise ValueError("Website root must be a canonical direct child of the data root")
    safe_id(root.name)
    if not create and not root.is_dir():
        raise ValueError("Website has not been staged")
    directory(root, 0o755)
    directory(root / "releases", 0o755)
    directory(root / "metadata", 0o700)
    directory(root / "metadata/releases", 0o700)
    return root


@contextmanager
def locked(root):
    lock = root / "metadata/lock"
    descriptor = os.open(lock, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(descriptor, "w") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def file_hash(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def safe_file(name):
    if (not isinstance(name, str) or not name or "\\" in name
            or any(ord(c) < 32 or ord(c) == 127 for c in name)
            or any(part in ("", ".", "..") or part.startswith(".") for part in name.split("/"))
            or Path(name).suffix.lower() not in EXTENSIONS):
        raise ValueError("Unsafe or nonpublic release file")


def inventory(path):
    if path.is_symlink() or not path.is_dir() or path.resolve() != path:
        raise ValueError("Public files must be a canonical real directory")
    files = {}

    def scan_error(error):
        raise error

    for parent, directories, names in os.walk(path, onerror=scan_error):
        for entry in directories + names:
            item = Path(parent) / entry
            if item.is_symlink() or entry.startswith("."):
                raise ValueError("Hidden files and symbolic links cannot be published")
            if item.is_dir() and not os.access(item, os.R_OK | os.X_OK):
                raise ValueError("Cannot inspect a public directory")
        for entry in sorted(names):
            item = Path(parent) / entry
            if not item.is_file():
                raise ValueError("Only regular static files can be published")
            name = item.relative_to(path).as_posix()
            safe_file(name)
            files[name] = file_hash(item)
    if not REQUIRED.issubset(files):
        raise ValueError("Missing required website pages")
    return files


def read_json(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Missing regular metadata file")
    try:
        return json.loads(path.read_text())
    except (ValueError, UnicodeError):
        raise ValueError("Invalid website metadata") from None


def atomic_json(path, value):
    temporary = path.with_name("." + path.name + "-" + secrets.token_hex(6))
    try:
        descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w") as stream:
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def stage(source, root, release):
    safe_id(release)
    source = Path(source).absolute()
    files = inventory(source)
    root = website_root(root, create=True)
    if root == source or root in source.parents or source in root.parents:
        raise ValueError("Source and website root must be separate")
    with locked(root):
        target = root / "releases" / release
        manifest_path = root / "metadata/releases" / (release + ".json")
        if target.exists() or target.is_symlink() or manifest_path.exists() or manifest_path.is_symlink():
            raise ValueError("Release already exists")
        temporary = root / "releases" / (".stage-" + secrets.token_hex(6))
        try:
            shutil.copytree(source, temporary, symlinks=True)
            if inventory(temporary) != files:
                raise ValueError("Source changed while staging")
            temporary.chmod(0o755)
            for item in temporary.rglob("*"):
                item.chmod(0o755 if item.is_dir() else 0o644)
            os.rename(temporary, target)
            atomic_json(manifest_path, {"format": 1, "release": release, "files": files})
        finally:
            if temporary.exists():
                shutil.rmtree(temporary)
        _verify(root, release)
    return str(target)


def _verify(root, release):
    safe_id(release)
    manifest = read_json(root / "metadata/releases" / (release + ".json"))
    if (not isinstance(manifest, dict) or manifest.get("format") != 1
            or manifest.get("release") != release or not isinstance(manifest.get("files"), dict)):
        raise ValueError("Invalid release manifest")
    for name, digest in manifest["files"].items():
        safe_file(name)
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid release checksum")
    if inventory(root / "releases" / release) != manifest["files"]:
        raise ValueError("Release inventory or SHA-256 mismatch")
    return manifest


def verify(root, release):
    root = website_root(root)
    with locked(root):
        return _verify(root, release)


def _status(root):
    current = root / "current"
    release = None
    if current.is_symlink():
        target = os.readlink(current)
        if not target.startswith("releases/"):
            raise ValueError("Current link is outside website releases")
        release = safe_id(target.removeprefix("releases/"))
        if current.resolve() != root / "releases" / release or not current.is_dir():
            raise ValueError("Invalid current release")
    elif current.exists():
        raise ValueError("Current must be a managed symbolic link")
    state_path = root / "metadata/state.json"
    state = read_json(state_path) if state_path.exists() or state_path.is_symlink() else {}
    if not isinstance(state, dict):
        raise ValueError("Invalid activation state")
    previous = state.get("previous")
    if previous is not None:
        safe_id(previous)
    return {"current": release, "previous": previous}


def status(root):
    root = website_root(root)
    with locked(root):
        return _status(root)


def _activate(root, release):
    _verify(root, release)
    before = _status(root)
    if before["current"] == release:
        return before
    state_path = root / "metadata/state.json"
    temporary = root / (".current-" + secrets.token_hex(6))
    # Persist the previous target before switching; the live pointer is the commit.
    # A process crash before the switch leaves rollback a harmless no-op.
    atomic_json(state_path, {"previous": before["current"]})
    try:
        temporary.symlink_to("releases/" + release)
        os.replace(temporary, root / "current")
    except OSError:
        atomic_json(state_path, {"previous": before["previous"]})
        raise
    finally:
        temporary.unlink(missing_ok=True)
    return _status(root)


def activate(root, release):
    root = website_root(root)
    with locked(root):
        return _activate(root, release)


def rollback(root):
    root = website_root(root)
    with locked(root):
        previous = _status(root)["previous"]
        if previous is None:
            raise ValueError("No previous release available")
        return _activate(root, previous)


class JsonArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError(message)


def main():
    parser = JsonArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for command in ("stage", "activate", "verify", "rollback", "status"):
        item = sub.add_parser(command)
        item.add_argument("--root", required=True)
        if command in ("stage", "activate", "verify"):
            item.add_argument("--release", required=True)
        if command == "stage":
            item.add_argument("--source", required=True)
    try:
        args = parser.parse_args()
        if args.command == "stage":
            result = stage(args.source, args.root, args.release)
        elif args.command == "activate":
            result = activate(args.root, args.release)
        elif args.command == "verify":
            manifest = verify(args.root, args.release)
            result = {"release": args.release, "verified_files": len(manifest["files"])}
        elif args.command == "rollback":
            result = rollback(args.root)
        else:
            result = status(args.root)
        print(json.dumps({"ok": True, "result": result}, ensure_ascii=False))
        return 0
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"ok": False, "error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
