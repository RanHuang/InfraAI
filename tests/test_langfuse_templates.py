import shlex
import xml.etree.ElementTree as ET
from pathlib import Path

import jinja2
import pytest

ROOT = Path(__file__).resolve().parents[1]
LANGFUSE = ROOT / "modules" / "langfuse" / "template"
CADDY = ROOT / "modules" / "caddy" / "template"
REDIS = ROOT / "modules" / "redis" / "template"
CLICKHOUSE = ROOT / "modules" / "clickhouse" / "template"


def renderer(directory):
    environment = jinja2.Environment(
        loader=jinja2.FileSystemLoader(str(directory)),
        undefined=jinja2.StrictUndefined,
        keep_trailing_newline=True,
        trim_blocks=True,
    )
    environment.filters["quote"] = shlex.quote

    def render_template(name, **values):
        return environment.get_template(name).render(**values)

    return render_template


@pytest.fixture(scope="module")
def render_langfuse():
    return renderer(LANGFUSE)


@pytest.fixture(scope="module")
def render_caddy():
    return renderer(CADDY)


@pytest.fixture(scope="module")
def render_redis():
    return renderer(REDIS)


@pytest.fixture(scope="module")
def render_clickhouse():
    return renderer(CLICKHOUSE)


def test_container_start_runs_foreground_without_pull(render_langfuse):
    script = render_langfuse(
        "container-start.sh.j2",
        container_name="langfuse-web",
        docker_bin="/usr/bin/docker",
        container_args=["--network", "host", "--env-file", "/opt/infra/langfuse/web.env"],
        image="langfuse/langfuse:4.72.0-subpath",
        command_args=[],
    )
    assert "exec /usr/bin/docker run" in script
    assert "--pull=never" in script
    assert "--detach" not in script
    assert "docker compose" not in script


def test_container_unit_waits_for_dependencies(render_langfuse):
    unit = render_langfuse(
        "container.service.j2",
        service_name="Langfuse Web",
        container_name="langfuse-web",
        start_script="/opt/infra/langfuse/langfuse-web-start.sh",
        docker_bin="/usr/bin/docker",
        dependencies=[
            "postgresql.service", "redis.service",
            "clickhouse.service", "minio.service",
        ],
        runtime_home="/opt/infra/langfuse",
    )
    lines = unit.splitlines()
    assert (
        "Wants=docker.service postgresql.service redis.service "
        "clickhouse.service minio.service"
    ) in lines
    assert (
        "After=docker.service network-online.target postgresql.service "
        "redis.service clickhouse.service minio.service"
    ) in lines
    assert (
        "PartOf=postgresql.service redis.service clickhouse.service "
        "minio.service"
    ) in lines
    assert "ExecStartPre=/usr/bin/python3 /opt/infra/langfuse/runtime.py wait application-dependencies" in unit
    assert "Restart=on-failure" in unit


def test_langfuse_caddy_snippet_http(render_langfuse):
    text = render_langfuse(
        "langfuse.caddy.j2",
        domain="runtime.example.test",
        tls_enabled=False,
        http_port=8080,
        https_port=8443,
        base_path="/langfuse",
        web_port=3100,
    )
    assert "http://runtime.example.test:8080 {" in text
    assert "handle /langfuse* {" in text
    assert "reverse_proxy 127.0.0.1:3100" in text


def test_langfuse_caddy_snippet_https(render_langfuse):
    text = render_langfuse(
        "langfuse.caddy.j2",
        domain="runtime.example.test",
        tls_enabled=True,
        http_port=8080,
        https_port=8443,
        base_path="/langfuse",
        web_port=3100,
    )
    assert "https://runtime.example.test:8443 {" in text
    assert "handle /langfuse* {" in text
    assert "tls internal" not in text


def test_caddyfile_disables_implicit_https_in_http_mode(render_caddy):
    text = render_caddy(
        "Caddyfile.j2",
        http_port=8080,
        https_port=8443,
        tls_enabled=False,
        sites_dir="/etc/caddy/sites.d",
    )
    assert "auto_https off" in text
    assert "import /etc/caddy/sites.d/*.caddy" in text


def test_caddyfile_keeps_acme_enabled_in_tls_mode(render_caddy):
    text = render_caddy(
        "Caddyfile.j2",
        http_port=8080,
        https_port=8443,
        tls_enabled=True,
        sites_dir="/etc/caddy/sites.d",
    )
    assert "auto_https off" not in text
    assert "import /etc/caddy/sites.d/*.caddy" in text


def test_redis_configuration_contract(render_redis):
    text = render_redis(
        "redis.conf.j2",
        redis_port=6380,
        redis_data_dir="/data00/redis",
        redis_log_dir="/opt/infra/log/redis",
        redis_maxmemory="2gb",
    )
    for expected in (
        "bind 0.0.0.0", "port 6380", "appendonly yes",
        "maxmemory-policy noeviction", "requirepass __TARGET_REDIS_PASSWORD__",
        "daemonize no",
    ):
        assert expected in text


def test_clickhouse_configuration_is_single_node(render_clickhouse):
    text = render_clickhouse(
        "config.xml.j2",
        http_port=8123,
        native_port=19000,
        data_dir="/data00/clickhouse",
        log_dir="/opt/infra/log/clickhouse",
        users_file="/opt/infra/clickhouse-config/users.xml",
        max_memory_ratio=0.25,
    )
    root = ET.fromstring(text)
    assert root.findtext("listen_host") == "0.0.0.0"
    assert root.findtext("tcp_port") == "19000"
    assert root.findtext("query_log/table") == "query_log"
    assert root.findtext("user_directories/local_directory/path") == (
        "/data00/clickhouse/access/"
    )
    assert root.find("remote_servers") is None


def test_clickhouse_users_template_uses_target_token(render_clickhouse):
    text = render_clickhouse("users.xml.j2")
    assert "__TARGET_CLICKHOUSE_ADMIN_SHA256__" in text
    assert "<access_management>1</access_management>" in text


def test_runtime_env_template_is_non_secret(render_langfuse):
    text = render_langfuse(
        "runtime.env.j2",
        domain="runtime.example.test",
        tls_enabled=False,
        external_tls_terminated=False,
        http_port=80,
        https_port=443,
        web_port=3000,
        worker_port=3030,
        base_path="/langfuse",
        postgresql_connection="/opt/infra/postgresql/connection.env",
        redis_connection="/opt/infra/redis/connection.env",
        clickhouse_connection="/opt/infra/clickhouse/connection.env",
        minio_connection="/opt/infra/minio/connection.env",
        postgresql_container="postgresql",
        state_dir="/opt/infra/langfuse/state",
        minio_policy_file="/opt/infra/langfuse/policy.json",
    )
    assert "LANGFUSE_BASE_PATH=/langfuse" in text
    assert "LANGFUSE_POSTGRESQL_CONNECTION=" in text
    assert "LANGFUSE_TLS_ENABLED=false" in text
    assert "LANGFUSE_EXTERNAL_TLS_TERMINATED=false" in text
    assert "PASSWORD" not in text
    assert "SECRET" not in text
