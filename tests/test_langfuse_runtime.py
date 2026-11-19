import contextlib
import importlib.util
import io
import json
import stat
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNTIME_FILE = ROOT / "modules" / "langfuse" / "files" / "runtime.py"
SECRET_FILE = ROOT / "utils" / "target" / "generate_secrets.py"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def runtime_module():
    return _load("langfuse_runtime", RUNTIME_FILE)


@pytest.fixture(scope="module")
def secret_module():
    return _load("target_generate_secrets", SECRET_FILE)


@pytest.fixture
def secret_values(secret_module):
    return secret_module.new_values("langfuse")


@pytest.fixture
def config():
    return {
        "domain": "runtime.example.test",
        "tls_enabled": False,
        "http_port": 8080,
        "https_port": 8443,
        "web_port": 3100,
        "worker_port": 3130,
        "base_path": "/langfuse",
        "postgresql_connection": "",
        "redis_connection": "",
        "clickhouse_connection": "",
        "minio_connection": "",
        "postgresql_container": "postgresql",
        "state_dir": "",
        "minio_policy_file": "",
    }


@pytest.fixture
def connections(tmp_path):
    return {
        "postgresql": {
            "POSTGRES_HOST": "127.0.0.1",
            "POSTGRES_PORT": "5433",
            "POSTGRES_ADMIN_USER": "postgres",
            "POSTGRES_ADMIN_PASSWORD": "a" * 64,
            "POSTGRES_ADMIN_DATABASE": "postgres",
        },
        "redis": {
            "REDIS_HOST": "127.0.0.1",
            "REDIS_PORT": "6381",
            "REDIS_PASSWORD": "b" * 64,
        },
        "clickhouse": {
            "CLICKHOUSE_HOST": "127.0.0.1",
            "CLICKHOUSE_HTTP_PORT": "8124",
            "CLICKHOUSE_NATIVE_PORT": "19001",
            "CLICKHOUSE_ADMIN_USER": "default",
            "CLICKHOUSE_ADMIN_PASSWORD": "c" * 64,
            "CLICKHOUSE_BINARY": "/opt/infra/clickhouse/clickhouse",
        },
        "minio": {
            "MINIO_ENDPOINT": "http://127.0.0.1:9100",
            "MINIO_API_PORT": "9100",
            "MINIO_CONSOLE_PORT": "9101",
            "MINIO_ROOT_USER": "minio0123456789abcdef",
            "MINIO_ROOT_PASSWORD": "d" * 64,
            "MINIO_MC_BIN": "/opt/infra/minio/bin/mc",
        },
    }


def write_root(tmp_path, config, secrets, secret_module, connections):
    root = tmp_path / "langfuse"
    root.mkdir()
    (root / "state").mkdir()
    (root / "policy.json").write_text("{}\n")
    paths = {}
    for name, values in connections.items():
        path = tmp_path / f"{name}.connection.env"
        path.write_text("".join(f"{key}={value}\n" for key, value in values.items()))
        paths[name] = path
    config = dict(config)
    config["postgresql_connection"] = str(paths["postgresql"])
    config["redis_connection"] = str(paths["redis"])
    config["clickhouse_connection"] = str(paths["clickhouse"])
    config["minio_connection"] = str(paths["minio"])
    config["state_dir"] = str(root / "state")
    config["minio_policy_file"] = str(root / "policy.json")
    lines = []
    for key, value in config.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        lines.append(f"LANGFUSE_{key.upper()}={value}")
    (root / "runtime.env").write_text("\n".join(lines) + "\n")
    (root / "secrets.env").write_text(secret_module.serialize("langfuse", secrets).decode())
    return root, config


def test_app_environment_uses_subpath_and_connection_contracts(
    runtime_module, config, secret_values, secret_module, connections, tmp_path
):
    root, config = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    values = runtime_module.build_app_env(
        runtime_module.load_config(root),
        secret_values,
        connections,
        "web",
    )
    assert values["NEXTAUTH_URL"] == "http://runtime.example.test:8080/langfuse"
    assert values["NEXT_PUBLIC_BASE_PATH"] == "/langfuse"
    assert "127.0.0.1:5433/langfuse" in values["DATABASE_URL"]
    assert values["CLICKHOUSE_URL"] == "http://127.0.0.1:8124"
    assert values["CLICKHOUSE_MIGRATION_URL"] == "clickhouse://127.0.0.1:19001"
    assert values["REDIS_PORT"] == "6381"
    assert values["REDIS_AUTH"] == "b" * 64
    assert values["LANGFUSE_S3_EVENT_UPLOAD_ENDPOINT"] == "http://127.0.0.1:9100"
    assert values["LANGFUSE_MIGRATION_V4_ALLOW_PREVIEW_OPT_IN"] == "true"
    assert values["PORT"] == "3100"
    assert values["HOSTNAME"] == "0.0.0.0"
    assert values["TELEMETRY_ENABLED"] == "false"


def test_worker_environment_has_no_web_only_secrets(
    runtime_module, config, secret_values, secret_module, connections, tmp_path
):
    root, _ = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    worker = runtime_module.build_app_env(
        runtime_module.load_config(root), secret_values, connections, "worker"
    )
    web = runtime_module.build_app_env(
        runtime_module.load_config(root), secret_values, connections, "web"
    )
    assert worker["PORT"] == "3130"
    assert web["PORT"] == "3100"
    assert "NEXTAUTH_SECRET" not in worker
    assert not any(key.startswith("LANGFUSE_INIT_") for key in worker)
    assert "NEXTAUTH_SECRET" in web


def test_https_public_url_omits_standard_port(runtime_module):
    config = {
        "domain": "runtime.example.test",
        "tls_enabled": True,
        "http_port": 80,
        "https_port": 443,
        "base_path": "/langfuse",
    }
    assert runtime_module.public_url(config) == (
        "https://runtime.example.test/langfuse"
    )
    config["https_port"] = 8443
    assert runtime_module.public_url(config) == (
        "https://runtime.example.test:8443/langfuse"
    )


def test_external_tls_termination_uses_https_without_enabling_caddy_tls(
    runtime_module
):
    config = {
        "domain": "runtime.example.test",
        "tls_enabled": False,
        "external_tls_terminated": True,
        "http_port": 80,
        "https_port": 443,
        "base_path": "/langfuse",
    }
    assert runtime_module.public_url(config) == (
        "https://runtime.example.test/langfuse"
    )


def test_render_env_writes_only_application_files(
    runtime_module, config, secret_values, secret_module, connections, tmp_path
):
    root, _ = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    result = runtime_module.render_env(root)
    assert result["changed"] is True
    assert set(result["services"]) == {"web", "worker"}
    for name in ("web.env", "worker.env"):
        path = root / name
        assert path.exists()
        assert stat.S_IMODE(path.stat().st_mode) == 0o600
    for absent in ("postgresql.env", "minio.env", "redis.conf"):
        assert not (root / absent).exists()
    second = runtime_module.render_env(root)
    assert second["changed"] is False
    assert (root / "secrets.env").exists()


def test_clickhouse_grants_cover_worker_system_tables():
    source = RUNTIME_FILE.read_text(encoding="utf-8")
    assert "GRANT SELECT ON system.query_log" in source
    assert "GRANT SELECT ON system.parts" in source


def test_web_probe_translates_connection_errors(
    runtime_module, config, monkeypatch
):
    import urllib.error

    monkeypatch.setattr(
        runtime_module, "http_request",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            urllib.error.URLError("connection refused")
        ),
    )
    with pytest.raises(runtime_module.RuntimeFailure) as error:
        runtime_module.probe_web(config)
    assert error.value.code == "web_not_ready"


def test_initialization_markers_exclude_redis(runtime_module):
    assert runtime_module.MARKER_SERVICES == (
        "postgresql", "clickhouse", "minio"
    )


def test_check_endpoint_uses_base_path(
    runtime_module, config, secret_values, secret_module, connections, tmp_path
):
    root, _ = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    calls = []

    def fake_request(method, url, **kwargs):
        calls.append(url)
        return 200, b"", {}

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(runtime_module, "http_request", fake_request)
    try:
        runtime_module.check_endpoint("http", root, timeout=0)
    finally:
        monkeypatch.undo()
    assert calls == [
        "http://runtime.example.test:8080/langfuse/api/public/health"
    ]


def test_failed_initialization_does_not_mark_success(
    runtime_module, config, secret_values, secret_module, connections, tmp_path,
    monkeypatch,
):
    root, config = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    config = runtime_module.load_config(root)

    def fail_operation(*args, **kwargs):
        raise RuntimeError("minio_initialization_failed")

    monkeypatch.setattr(runtime_module, "initialize_minio", fail_operation)
    marker = runtime_module.marker_path(root, "minio")
    with pytest.raises(RuntimeError, match="minio"):
        runtime_module.initialize_once(
            "minio", marker, config, secret_values
        )
    assert not marker.exists()


def test_successful_initialization_writes_marker_once(
    runtime_module, config, secret_values, secret_module, connections, tmp_path,
    monkeypatch,
):
    root, config = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    config = runtime_module.load_config(root)
    monkeypatch.setattr(
        runtime_module, "initialize_postgresql", lambda *args: None
    )
    monkeypatch.setattr(
        runtime_module, "verify_initialized", lambda *args: None
    )
    marker = runtime_module.marker_path(root, "postgresql")
    assert runtime_module.initialize_once(
        "postgresql", marker, config, secret_values
    ) is True
    assert marker.exists()
    assert runtime_module.initialize_once(
        "postgresql", marker, config, secret_values
    ) is False


def test_wait_requires_initialization_markers(
    runtime_module, config, secret_values, secret_module, connections, tmp_path,
    monkeypatch,
):
    root, _ = write_root(
        tmp_path, config, secret_values, secret_module, connections
    )
    monkeypatch.setattr(runtime_module, "check_tcp", lambda *args: None)
    with pytest.raises(runtime_module.RuntimeFailure) as error:
        runtime_module.wait("application-dependencies", root, timeout=-1)
    assert error.value.code == "wait_timeout"
    assert error.value.service in {"postgresql", "redis", "clickhouse", "minio"}


def test_error_output_does_not_leak_secrets(
    runtime_module, secret_values
):
    failure = runtime_module.RuntimeFailure(
        "minio_verification_failed", "minio"
    )
    stderr = io.StringIO()
    with contextlib.redirect_stderr(stderr):
        runtime_module.report_failure(failure)
    output = stderr.getvalue()
    assert json.loads(output)["ok"] is False
    assert secret_values["MINIO_APP_SECRET_KEY"] not in output
