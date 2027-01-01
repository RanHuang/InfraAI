#!/usr/bin/env python3
"""Generate and validate private component secret files on the target host.

Each component owns exactly one file. Generation is atomic, idempotent, and
never prints secret values.
"""

import argparse
import json
import os
import re
import secrets
import stat
import sys
import uuid
from pathlib import Path

VALUE_PATTERN = re.compile(r"^[0-9A-Za-z_.:@/-]{1,512}$")
TOKEN_FIELDS = {
    "POSTGRES_ADMIN_PASSWORD",
    "DATABASE_ROOT_PASSWORD",
    "REDIS_PASSWORD",
    "CLICKHOUSE_ADMIN_PASSWORD",
    "MINIO_ROOT_PASSWORD",
    "DATABASE_PASSWORD",
    "MINIO_APP_SECRET_KEY",
    "NEXTAUTH_SECRET",
    "SALT",
    "ENCRYPTION_KEY",
    "LANGFUSE_INIT_USER_PASSWORD",
    "REGISTRY_PASSWORD",
}

LANGFUSE_KEYS = (
    "DATABASE_USER",
    "DATABASE_PASSWORD",
    "DATABASE_NAME",
    "CLICKHOUSE_USER",
    "CLICKHOUSE_PASSWORD",
    "CLICKHOUSE_DATABASE",
    "MINIO_APP_ACCESS_KEY",
    "MINIO_APP_SECRET_KEY",
    "NEXTAUTH_SECRET",
    "SALT",
    "ENCRYPTION_KEY",
    "LANGFUSE_INIT_ORG_ID",
    "LANGFUSE_INIT_PROJECT_ID",
    "LANGFUSE_INIT_USER_EMAIL",
    "LANGFUSE_INIT_USER_PASSWORD",
    "LANGFUSE_INIT_PROJECT_PUBLIC_KEY",
    "LANGFUSE_INIT_PROJECT_SECRET_KEY",
)

PROFILES = {
    "postgresql": (
        "POSTGRES_ADMIN_USER",
        "POSTGRES_ADMIN_PASSWORD",
    ),
    "database": (
        "DATABASE_ROOT_USER",
        "DATABASE_ROOT_PASSWORD",
    ),
    "redis": (
        "REDIS_PASSWORD",
    ),
    "clickhouse": (
        "CLICKHOUSE_ADMIN_USER",
        "CLICKHOUSE_ADMIN_PASSWORD",
    ),
    "minio": (
        "MINIO_ROOT_USER",
        "MINIO_ROOT_PASSWORD",
    ),
    "langfuse": LANGFUSE_KEYS,
    "registry": (
        "REGISTRY_USERNAME",
        "REGISTRY_PASSWORD",
    ),
}


class SecretError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def new_values(profile):
    token = lambda: secrets.token_hex(32)
    if profile == "postgresql":
        return {
            "POSTGRES_ADMIN_USER": "postgres",
            "POSTGRES_ADMIN_PASSWORD": token(),
        }
    if profile == "database":
        return {
            "DATABASE_ROOT_USER": "root",
            "DATABASE_ROOT_PASSWORD": token(),
        }
    if profile == "redis":
        return {"REDIS_PASSWORD": token()}
    if profile == "clickhouse":
        return {
            "CLICKHOUSE_ADMIN_USER": "default",
            "CLICKHOUSE_ADMIN_PASSWORD": token(),
        }
    if profile == "minio":
        return {
            "MINIO_ROOT_USER": "minio" + secrets.token_hex(8),
            "MINIO_ROOT_PASSWORD": token(),
        }
    if profile == "langfuse":
        return {
            "DATABASE_USER": "langfuse",
            "DATABASE_PASSWORD": token(),
            "DATABASE_NAME": "langfuse",
            "CLICKHOUSE_USER": "langfuse",
            "CLICKHOUSE_PASSWORD": token(),
            "CLICKHOUSE_DATABASE": "langfuse",
            "MINIO_APP_ACCESS_KEY": "lfapp" + secrets.token_hex(8),
            "MINIO_APP_SECRET_KEY": token(),
            "NEXTAUTH_SECRET": token(),
            "SALT": token(),
            "ENCRYPTION_KEY": token(),
            "LANGFUSE_INIT_ORG_ID": str(uuid.uuid4()),
            "LANGFUSE_INIT_PROJECT_ID": str(uuid.uuid4()),
            "LANGFUSE_INIT_USER_EMAIL": (
                "admin-" + secrets.token_hex(6) + "@example.invalid"
            ),
            "LANGFUSE_INIT_USER_PASSWORD": token(),
            "LANGFUSE_INIT_PROJECT_PUBLIC_KEY": (
                "pk-lf-" + str(uuid.uuid4())
            ),
            "LANGFUSE_INIT_PROJECT_SECRET_KEY": "sk-lf-" + token(),
        }
    if profile == "registry":
        return {
            "REGISTRY_USERNAME": "infraai",
            "REGISTRY_PASSWORD": token(),
        }
    raise SecretError("secret_profile_invalid")


def parse_values(text):
    values = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise SecretError("secret_schema_invalid")
        key, value = line.split("=", 1)
        if key in values:
            raise SecretError("secret_schema_invalid")
        values[key] = value
    return values


def validate_values(profile, values):
    if set(values) != set(PROFILES[profile]):
        raise SecretError("secret_schema_invalid")
    for key in PROFILES[profile]:
        value = values[key]
        if not isinstance(value, str) or not VALUE_PATTERN.fullmatch(value):
            raise SecretError("secret_schema_invalid")
    for key in PROFILES[profile]:
        if key in TOKEN_FIELDS and len(values[key]) != 64:
            raise SecretError("secret_schema_invalid")
    if profile == "langfuse":
        if not values["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"].startswith("pk-lf-"):
            raise SecretError("secret_schema_invalid")
        if not values["LANGFUSE_INIT_PROJECT_SECRET_KEY"].startswith("sk-lf-"):
            raise SecretError("secret_schema_invalid")
    if profile == "minio":
        if not values["MINIO_ROOT_USER"].startswith("minio"):
            raise SecretError("secret_schema_invalid")


def serialize(profile, values):
    return "".join(f"{key}={values[key]}\n" for key in PROFILES[profile]).encode()


def validate_existing(profile, path):
    if path.is_symlink():
        raise SecretError("secret_target_symlink")
    if not path.is_file():
        raise SecretError("secret_path_invalid")
    if stat.S_IMODE(path.stat().st_mode) != 0o600:
        raise SecretError("secret_permissions_insecure")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        raise SecretError("secret_schema_invalid")
    values = parse_values(text)
    validate_values(profile, values)
    return values


def prepare_parent(path):
    parent = path.parent
    if parent.is_symlink():
        raise SecretError("secret_parent_symlink")
    if parent.exists():
        if not parent.is_dir():
            raise SecretError("secret_path_invalid")
        if stat.S_IMODE(parent.stat().st_mode) & 0o077:
            raise SecretError("secret_parent_insecure")
        return
    try:
        parent.mkdir(parents=True, mode=0o700)
    except FileExistsError:
        pass
    os.chmod(parent, 0o700)


def write_atomically(path, payload, profile):
    temporary = path.with_name(
        f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    )
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            validate_existing(profile, path)
    finally:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
    directory = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(directory)
    finally:
        os.close(directory)


def ensure_secrets(path, profile):
    path = Path(path)
    prepare_parent(path)
    if path.exists() or path.is_symlink():
        validate_existing(profile, path)
        return
    write_atomically(path, serialize(profile, new_values(profile)), profile)


def fail(code):
    print(json.dumps({"ok": False, "error": code}), file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Generate or validate a component secrets file"
    )
    parser.add_argument("path", help="absolute path to secrets.env")
    parser.add_argument("--profile", required=True, choices=sorted(PROFILES))
    parser.add_argument(
        "--validate",
        action="store_true",
        help="only validate an existing file",
    )
    args = parser.parse_args(argv)
    path = Path(args.path)
    if not path.is_absolute():
        return fail("secret_path_invalid")
    try:
        if args.validate:
            validate_existing(args.profile, path)
        else:
            ensure_secrets(path, args.profile)
    except SecretError as error:
        return fail(error.code)
    except OSError:
        return fail("secret_generation_failed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
