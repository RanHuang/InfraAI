#!/usr/bin/env python3
"""Render environment files or secret-bearing templates on the target host.

Inputs come from a component-owned secrets file. Outputs are written
atomically with an explicit mode and never printed.
"""

import argparse
import hashlib
import json
import os
import re
import sys
import uuid
from pathlib import Path

KEY_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]*$")
TOKEN_PREFIX = "__TARGET_"


class RenderError(RuntimeError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def load_secrets(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise RenderError("secrets_format_invalid")
        key, value = line.split("=", 1)
        if not KEY_PATTERN.fullmatch(key):
            raise RenderError("secrets_format_invalid")
        values[key] = value
    return values


def resolve(expression, secrets, hashed=False):
    if expression.startswith("@"):
        key = expression[1:]
        if key not in secrets:
            raise RenderError("secret_reference_missing")
        value = secrets[key]
    elif expression.startswith("sha256:@"):
        key = expression[len("sha256:@"):]
        if key not in secrets:
            raise RenderError("secret_reference_missing")
        value = hashlib.sha256(secrets[key].encode("utf-8")).hexdigest()
    else:
        value = expression
    if hashed:
        value = hashlib.sha256(value.encode("utf-8")).hexdigest()
    if any(character in value for character in ("\n", "\r", "\x00")):
        raise RenderError("render_value_invalid")
    return value


def parse_assignments(assignments, token_mode=False):
    pattern = re.compile(r"^__TARGET_[A-Z0-9_]+$") if token_mode else KEY_PATTERN
    parsed = []
    for assignment in assignments:
        if "=" not in assignment:
            raise RenderError("render_assignment_invalid")
        key, expression = assignment.split("=", 1)
        if not pattern.fullmatch(key):
            raise RenderError("render_assignment_invalid")
        parsed.append((key, expression))
    return parsed


def render_env(secrets, assignments):
    lines = []
    for key, expression in parse_assignments(assignments):
        if expression.startswith("sha256:@"):
            raise RenderError("render_assignment_invalid")
        lines.append(f"{key}={resolve(expression, secrets)}\n")
    return "".join(lines)


def render_template(secrets, template_path, assignments):
    text = Path(template_path).read_text(encoding="utf-8")
    for token, expression in parse_assignments(assignments, token_mode=True):
        text = text.replace(token, resolve(expression, secrets))
    if TOKEN_PREFIX in text:
        raise RenderError("render_token_unresolved")
    return text


def atomic_write(path, content, mode):
    path = Path(path)
    payload = content.encode("utf-8")
    if path.exists() and path.read_bytes() == payload:
        return False
    temporary = path.with_name(
        f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp"
    )
    with open(temporary, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, int(mode, 8))
    os.replace(temporary, path)
    return True


def fail(code):
    print(json.dumps({"ok": False, "error": code}), file=sys.stderr)
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Render a component env file or secret template"
    )
    parser.add_argument("--secrets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--mode", choices=["env", "template"], default="env")
    parser.add_argument("--template")
    parser.add_argument("--file-mode", default="0600")
    parser.add_argument("assignments", nargs="+")
    args = parser.parse_args(argv)

    output = Path(args.output)
    if not output.is_absolute() or not output.parent.is_dir():
        return fail("render_output_invalid")
    try:
        secrets = load_secrets(args.secrets)
        if args.mode == "template":
            if not args.template:
                return fail("render_template_missing")
            content = render_template(
                secrets, args.template, args.assignments
            )
        else:
            content = render_env(secrets, args.assignments)
        changed = atomic_write(output, content, args.file_mode)
    except RenderError as error:
        return fail(error.code)
    except (OSError, UnicodeError):
        return fail("render_failed")
    print(json.dumps({"ok": True, "changed": changed}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
