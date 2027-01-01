import contextlib
import importlib.util
import io
import json
import os
import stat
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SECRET_FILE = ROOT / "utils" / "target" / "generate_secrets.py"
RENDER_FILE = ROOT / "utils" / "target" / "render_file.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def secret_module():
    return _load("target_generate_secrets", SECRET_FILE)


@pytest.fixture(scope="module")
def render_module():
    return _load("target_render_file", RENDER_FILE)


@pytest.mark.parametrize(
    "profile", ["postgresql", "database", "redis", "clickhouse", "minio", "langfuse", "registry"]
)
def test_profile_generation_is_private_and_idempotent(
    tmp_path, secret_module, profile
):
    path = tmp_path / profile / "secrets.env"
    secret_module.ensure_secrets(path, profile)
    before = path.read_bytes()
    secret_module.ensure_secrets(path, profile)
    assert path.read_bytes() == before
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    values = dict(line.split("=", 1) for line in before.decode().splitlines())
    assert set(values) == set(secret_module.PROFILES[profile])


def test_langfuse_profile_prefixes_and_distinct_values(secret_module):
    values = secret_module.new_values("langfuse")
    assert values["LANGFUSE_INIT_PROJECT_PUBLIC_KEY"].startswith("pk-lf-")
    assert values["LANGFUSE_INIT_PROJECT_SECRET_KEY"].startswith("sk-lf-")
    assert values["MINIO_APP_ACCESS_KEY"].startswith("lfapp")
    assert values["DATABASE_PASSWORD"] != values["CLICKHOUSE_PASSWORD"]


def test_minio_profile_user_prefix(secret_module):
    values = secret_module.new_values("minio")
    assert values["MINIO_ROOT_USER"].startswith("minio")
    assert len(values["MINIO_ROOT_PASSWORD"]) == 64


def test_invalid_existing_secret_is_rejected(tmp_path, secret_module):
    path = tmp_path / "runtime" / "secrets.env"
    path.parent.mkdir(mode=0o700)
    os.chmod(path.parent, 0o700)
    path.write_text("REDIS_PASSWORD=abc\n")
    os.chmod(path, 0o600)
    with pytest.raises(secret_module.SecretError, match="secret_schema_invalid"):
        secret_module.ensure_secrets(path, "redis")


def test_concurrent_generation_converges(tmp_path, secret_module):
    path = tmp_path / "redis" / "secrets.env"
    errors = []

    def generate():
        try:
            secret_module.ensure_secrets(path, "redis")
        except Exception as error:  # pragma: no cover - diagnostic only
            errors.append(error)

    threads = [threading.Thread(target=generate) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    secret_module.validate_existing("redis", path)


def test_render_env_uses_secret_references(tmp_path, secret_module, render_module):
    secrets = tmp_path / "secrets.env"
    secret_module.ensure_secrets(secrets, "postgresql")
    values = secret_module.validate_existing("postgresql", secrets)
    output = tmp_path / "connection.env"
    stdout = io.StringIO()
    with contextlib.redirect_stdout(stdout):
        status = render_module.main([
            "--secrets", str(secrets),
            "--output", str(output),
            "POSTGRES_HOST=127.0.0.1",
            "POSTGRES_PORT=5432",
            "POSTGRES_ADMIN_USER=@POSTGRES_ADMIN_USER",
            "POSTGRES_ADMIN_PASSWORD=@POSTGRES_ADMIN_PASSWORD",
        ])
    assert status == 0
    assert json.loads(stdout.getvalue())["changed"] is True
    text = output.read_text()
    assert "POSTGRES_ADMIN_USER=postgres" in text
    assert values["POSTGRES_ADMIN_PASSWORD"] in text
    assert stat.S_IMODE(output.stat().st_mode) == 0o600
    with contextlib.redirect_stdout(io.StringIO()):
        render_module.main([
            "--secrets", str(secrets),
            "--output", str(output),
            "POSTGRES_HOST=127.0.0.1",
            "POSTGRES_PORT=5432",
            "POSTGRES_ADMIN_USER=@POSTGRES_ADMIN_USER",
            "POSTGRES_ADMIN_PASSWORD=@POSTGRES_ADMIN_PASSWORD",
        ])
    assert output.read_text() == text


def test_render_template_replaces_tokens_and_hashes(
    tmp_path, secret_module, render_module
):
    secrets = tmp_path / "secrets.env"
    secret_module.ensure_secrets(secrets, "clickhouse")
    values = secret_module.validate_existing("clickhouse", secrets)
    template = tmp_path / "users.xml.template"
    template.write_text(
        "<clickhouse><password>__TARGET_CLICKHOUSE_ADMIN_SHA256__"
        "</password><networks>__TARGET_CLICKHOUSE_ADMIN_USER__"
        "</networks></clickhouse>\n"
    )
    output = tmp_path / "users.xml"
    status = render_module.main([
        "--mode", "template",
        "--template", str(template),
        "--secrets", str(secrets),
        "--output", str(output),
        "--file-mode", "0640",
        "__TARGET_CLICKHOUSE_ADMIN_SHA256__=sha256:@CLICKHOUSE_ADMIN_PASSWORD",
        "__TARGET_CLICKHOUSE_ADMIN_USER__=@CLICKHOUSE_ADMIN_USER",
    ])
    assert status == 0
    text = output.read_text()
    assert "__TARGET_" not in text
    assert values["CLICKHOUSE_ADMIN_USER"] in text
    import hashlib
    assert hashlib.sha256(
        values["CLICKHOUSE_ADMIN_PASSWORD"].encode()
    ).hexdigest() in text


def test_render_rejects_missing_secret_reference(
    tmp_path, secret_module, render_module
):
    secrets = tmp_path / "secrets.env"
    secret_module.ensure_secrets(secrets, "redis")
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        status = render_module.main([
            "--secrets", str(secrets),
            "--output", str(tmp_path / "out.env"),
            "REDIS_PASSWORD=@MISSING",
        ])
    assert status == 1
    assert "secret_reference_missing" in stderr.getvalue()
    assert not (tmp_path / "out.env").exists()


def test_render_does_not_print_secret_values(
    tmp_path, secret_module, render_module
):
    secrets = tmp_path / "secrets.env"
    secret_module.ensure_secrets(secrets, "minio")
    values = secret_module.validate_existing("minio", secrets)
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        render_module.main([
            "--secrets", str(secrets),
            "--output", str(tmp_path / "minio.env"),
            "MINIO_ROOT_USER=@MINIO_ROOT_USER",
            "MINIO_ROOT_PASSWORD=@MINIO_ROOT_PASSWORD",
        ])
    assert values["MINIO_ROOT_PASSWORD"] not in stdout.getvalue()
    assert values["MINIO_ROOT_PASSWORD"] not in stderr.getvalue()
