#!/usr/bin/env python3
"""Target-side helper for the Langfuse application component.

Dependency services are independent components. This helper reads their
connection contracts and never modifies their configuration.
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DATA_SERVICES = ("postgresql", "redis", "clickhouse", "minio")
MARKER_SERVICES = ("postgresql", "clickhouse", "minio")


class RuntimeFailure(RuntimeError):
    def __init__(self, code, service=None):
        super().__init__(code)
        self.code = code
        self.service = service


def load_env(path):
    values = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise RuntimeFailure("env_format_invalid")
        key, value = line.split("=", 1)
        values[key] = value
    return values


def load_config(root):
    env = load_env(Path(root) / "runtime.env")
    config = {}
    for key, value in env.items():
        if not key.startswith("LANGFUSE_"):
            continue
        name = key[len("LANGFUSE_"):].lower()
        if name in ("tls_enabled", "external_tls_terminated"):
            if value not in ("true", "false"):
                raise RuntimeFailure("runtime_config_invalid")
            config[name] = value == "true"
        elif name.endswith("_port"):
            if not value.isdigit():
                raise RuntimeFailure("runtime_config_invalid")
            config[name] = int(value)
        else:
            config[name] = value
    return config


def load_secrets(root):
    return load_env(Path(root) / "secrets.env")


def load_connections(config):
    return {
        name: load_env(config[f"{name}_connection"])
        for name in DATA_SERVICES
    }


def public_url(config):
    if config["tls_enabled"] or config.get("external_tls_terminated", False):
        scheme, port, standard = "https", config["https_port"], 443
    else:
        scheme, port, standard = "http", config["http_port"], 80
    suffix = "" if port == standard else f":{port}"
    return f"{scheme}://{config['domain']}{suffix}{config['base_path']}"


def build_app_env(config, secrets, connections, service):
    postgresql = connections["postgresql"]
    redis = connections["redis"]
    clickhouse = connections["clickhouse"]
    minio = connections["minio"]
    values = {
        "HOSTNAME": "0.0.0.0",
        "PORT": str(
            config["web_port"] if service == "web" else config["worker_port"]
        ),
        "NEXTAUTH_URL": public_url(config),
        "NEXT_PUBLIC_BASE_PATH": config["base_path"],
        "DATABASE_URL": (
            "postgresql://"
            + urllib.parse.quote(secrets["DATABASE_USER"], safe="")
            + ":"
            + urllib.parse.quote(secrets["DATABASE_PASSWORD"], safe="")
            + "@"
            + postgresql["POSTGRES_HOST"]
            + ":"
            + postgresql["POSTGRES_PORT"]
            + "/"
            + secrets["DATABASE_NAME"]
        ),
        "SALT": secrets["SALT"],
        "ENCRYPTION_KEY": secrets["ENCRYPTION_KEY"],
        "CLICKHOUSE_URL": (
            f"http://{clickhouse['CLICKHOUSE_HOST']}:"
            f"{clickhouse['CLICKHOUSE_HTTP_PORT']}"
        ),
        "CLICKHOUSE_MIGRATION_URL": (
            f"clickhouse://{clickhouse['CLICKHOUSE_HOST']}:"
            f"{clickhouse['CLICKHOUSE_NATIVE_PORT']}"
        ),
        "CLICKHOUSE_DB": secrets["CLICKHOUSE_DATABASE"],
        "CLICKHOUSE_USER": secrets["CLICKHOUSE_USER"],
        "CLICKHOUSE_PASSWORD": secrets["CLICKHOUSE_PASSWORD"],
        "CLICKHOUSE_CLUSTER_ENABLED": "false",
        "REDIS_HOST": redis["REDIS_HOST"],
        "REDIS_PORT": redis["REDIS_PORT"],
        "REDIS_AUTH": redis["REDIS_PASSWORD"],
        "REDIS_TLS_ENABLED": "false",
        "LANGFUSE_S3_EVENT_UPLOAD_BUCKET": "langfuse",
        "LANGFUSE_S3_EVENT_UPLOAD_REGION": "us-east-1",
        "LANGFUSE_S3_EVENT_UPLOAD_ACCESS_KEY_ID": secrets[
            "MINIO_APP_ACCESS_KEY"
        ],
        "LANGFUSE_S3_EVENT_UPLOAD_SECRET_ACCESS_KEY": secrets[
            "MINIO_APP_SECRET_KEY"
        ],
        "LANGFUSE_S3_EVENT_UPLOAD_ENDPOINT": minio["MINIO_ENDPOINT"],
        "LANGFUSE_S3_EVENT_UPLOAD_FORCE_PATH_STYLE": "true",
        "LANGFUSE_S3_EVENT_UPLOAD_PREFIX": "events/",
        "LANGFUSE_S3_MEDIA_UPLOAD_BUCKET": "langfuse",
        "LANGFUSE_S3_MEDIA_UPLOAD_REGION": "us-east-1",
        "LANGFUSE_S3_MEDIA_UPLOAD_ACCESS_KEY_ID": secrets[
            "MINIO_APP_ACCESS_KEY"
        ],
        "LANGFUSE_S3_MEDIA_UPLOAD_SECRET_ACCESS_KEY": secrets[
            "MINIO_APP_SECRET_KEY"
        ],
        "LANGFUSE_S3_MEDIA_UPLOAD_ENDPOINT": minio["MINIO_ENDPOINT"],
        "LANGFUSE_S3_MEDIA_UPLOAD_FORCE_PATH_STYLE": "true",
        "LANGFUSE_S3_MEDIA_UPLOAD_PREFIX": "media/",
        "LANGFUSE_S3_BATCH_EXPORT_ENABLED": "false",
        "LANGFUSE_MIGRATION_V4_ALLOW_PREVIEW_OPT_IN": "true",
        "TELEMETRY_ENABLED": "false",
    }
    if service == "web":
        values["NEXTAUTH_SECRET"] = secrets["NEXTAUTH_SECRET"]
        values.update({
            key: value for key, value in secrets.items()
            if key.startswith("LANGFUSE_INIT_")
        })
        values["LANGFUSE_INIT_ORG_NAME"] = "InfraAI"
        values["LANGFUSE_INIT_PROJECT_NAME"] = "Runtime Acceptance"
        values["LANGFUSE_INIT_USER_NAME"] = "Runtime Administrator"
    return values


def serialize_env(values):
    return "".join(f"{key}={values[key]}\n" for key in sorted(values))


def atomic_write(path, content, mode):
    path = Path(path)
    payload = content.encode("utf-8")
    if path.exists() and path.read_bytes() == payload:
        return False
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with open(temporary, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temporary, mode)
    os.replace(temporary, path)
    return True


def render_env(root):
    root = Path(root)
    config = load_config(root)
    secrets = load_secrets(root)
    connections = load_connections(config)
    outputs = {
        "web": (root / "web.env", 0o600),
        "worker": (root / "worker.env", 0o600),
    }
    changed = []
    for service, (path, mode) in outputs.items():
        content = serialize_env(
            build_app_env(config, secrets, connections, service)
        )
        if atomic_write(path, content, mode):
            changed.append(service)
    return {
        "ok": True,
        "changed": bool(changed),
        "services": changed,
    }


def run_command(argv, input_text=None, timeout=30):
    return subprocess.run(
        argv,
        input=input_text,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


def tcp_connect(host, port, timeout):
    return socket.create_connection((host, port), timeout=timeout)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def http_request(method, url, headers=None, body=None, timeout=5):
    request = urllib.request.Request(
        url, data=body, headers=headers or {}, method=method
    )
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(request, timeout=timeout) as response:
            return response.status, response.read(), dict(response.headers)
    except urllib.error.HTTPError as error:
        return error.code, error.read(), dict(error.headers)


def check_tcp(service, host, port):
    try:
        with tcp_connect(host, port, 5):
            return
    except OSError as error:
        raise RuntimeFailure(
            f"{service}_not_ready", service
        ) from error


def probe_web(config, secrets=None, connections=None):
    url = (
        f"http://127.0.0.1:{config['web_port']}"
        f"{config['base_path']}/api/public/ready"
    )
    try:
        status, _, _ = http_request("GET", url, timeout=5)
    except (urllib.error.URLError, OSError) as error:
        raise RuntimeFailure("web_not_ready", "web") from error
    if status != 200:
        raise RuntimeFailure("web_not_ready", "web")


def probe_worker(config, secrets=None, connections=None):
    for path in ("/api/ready", "/api/health"):
        url = f"http://127.0.0.1:{config['worker_port']}{path}"
        try:
            status, _, _ = http_request("GET", url, timeout=5)
        except (urllib.error.URLError, OSError) as error:
            raise RuntimeFailure("worker_not_ready", "worker") from error
        if status != 200:
            raise RuntimeFailure("worker_not_ready", "worker")


PROBES = {
    "web": probe_web,
    "worker": probe_worker,
}


def probe(service, config, secrets, connections):
    PROBES[service](config, secrets, connections)


def marker_path(root, service):
    return Path(root) / "state" / f"{service}.initialized"


def dependency_ports(config, connections):
    postgresql = connections["postgresql"]
    redis = connections["redis"]
    clickhouse = connections["clickhouse"]
    minio = connections["minio"]
    return {
        "postgresql": (postgresql["POSTGRES_HOST"], postgresql["POSTGRES_PORT"]),
        "redis": (redis["REDIS_HOST"], redis["REDIS_PORT"]),
        "clickhouse": (
            clickhouse["CLICKHOUSE_HOST"], clickhouse["CLICKHOUSE_HTTP_PORT"]
        ),
        "minio": (
            minio["MINIO_ENDPOINT"].split("//", 1)[-1].split(":", 1)[0],
            minio["MINIO_API_PORT"],
        ),
    }


def wait(service, root, timeout=300):
    root = Path(root)
    if service == "none":
        return
    config = load_config(root)
    secrets = load_secrets(root)
    connections = load_connections(config)
    deadline = time.monotonic() + timeout
    while True:
        try:
            if service == "application-dependencies":
                for name, (host, port) in dependency_ports(
                    config, connections
                ).items():
                    check_tcp(name, host, int(port))
                for name in MARKER_SERVICES:
                    if not marker_path(root, name).exists():
                        raise RuntimeFailure(
                            f"{name}_initialization_missing", name
                        )
            else:
                probe(service, config, secrets, connections)
            return
        except RuntimeFailure as failure:
            if time.monotonic() >= deadline:
                raise RuntimeFailure("wait_timeout", failure.service or service)
            time.sleep(2)


def clickhouse_headers(connection, user, password):
    return {
        "X-ClickHouse-User": user,
        "X-ClickHouse-Key": password,
    }


def clickhouse_query(config, connections, user, password, query, method="POST"):
    connection = connections["clickhouse"]
    encoded = urllib.parse.quote(query)
    url = (
        f"http://{connection['CLICKHOUSE_HOST']}:"
        f"{connection['CLICKHOUSE_HTTP_PORT']}/?query={encoded}"
    )
    try:
        status, body, _ = http_request(
            method,
            url,
            headers=clickhouse_headers(connection, user, password),
            timeout=15,
        )
    except (urllib.error.URLError, OSError) as error:
        raise RuntimeFailure("clickhouse_query_failed", "clickhouse") from error
    if status != 200:
        raise RuntimeFailure("clickhouse_query_failed", "clickhouse")
    return body


def initialize_postgresql(config, secrets, connections):
    connection = connections["postgresql"]
    user = secrets["DATABASE_USER"]
    database = secrets["DATABASE_NAME"]
    password = secrets["DATABASE_PASSWORD"]
    script = (
        f"\\set app_password '{password}'\n"
        "SELECT 'CREATE ROLE " + user + " LOGIN PASSWORD ' ||\n"
        "       quote_literal(:'app_password')\n"
        "WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '"
        + user + "')\n"
        "\\gexec\n"
        "SELECT 'CREATE DATABASE " + database + " OWNER " + user + "'\n"
        "WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = '"
        + database + "')\n"
        "\\gexec\n"
    )
    result = run_command(
        [
            "docker", "exec", "-i",
            config["postgresql_container"], "psql",
            "-v", "ON_ERROR_STOP=1",
            "-U", connection["POSTGRES_ADMIN_USER"],
            "-d", connection["POSTGRES_ADMIN_DATABASE"],
            "-f", "-",
        ],
        input_text=script,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeFailure("postgresql_initialization_failed", "postgresql")
    verify_postgresql(config, secrets, connections)


def verify_postgresql(config, secrets, connections):
    connection = connections["postgresql"]
    script = (
        'IFS= read -r pw\n'
        'PGPASSWORD="$pw" exec psql -h '
        + connection["POSTGRES_HOST"]
        + " -p "
        + connection["POSTGRES_PORT"]
        + " -U "
        + secrets["DATABASE_USER"]
        + " -d "
        + secrets["DATABASE_NAME"]
        + ' -tAc "SELECT 1"\n'
    )
    result = run_command(
        [
            "docker", "exec", "-i",
            config["postgresql_container"], "sh", "-c", script,
        ],
        input_text=secrets["DATABASE_PASSWORD"] + "\n",
        timeout=15,
    )
    if result.returncode != 0 or result.stdout.strip() != "1":
        raise RuntimeFailure("postgresql_verification_failed", "postgresql")


def ensure_clickhouse_grants(config, secrets, connections):
    user = secrets["CLICKHOUSE_USER"]
    database = secrets["CLICKHOUSE_DATABASE"]
    connection = connections["clickhouse"]
    for query in (
        f"GRANT ALL ON {database}.* TO {user}",
        f"GRANT SELECT ON system.query_log TO {user}",
        f"GRANT SELECT ON system.parts TO {user}",
    ):
        clickhouse_query(
            config, connections,
            connection["CLICKHOUSE_ADMIN_USER"],
            connection["CLICKHOUSE_ADMIN_PASSWORD"],
            query,
        )


def initialize_clickhouse(config, secrets, connections):
    user = secrets["CLICKHOUSE_USER"]
    database = secrets["CLICKHOUSE_DATABASE"]
    password = secrets["CLICKHOUSE_PASSWORD"]
    connection = connections["clickhouse"]
    clickhouse_query(
        config, connections,
        connection["CLICKHOUSE_ADMIN_USER"],
        connection["CLICKHOUSE_ADMIN_PASSWORD"],
        f"CREATE DATABASE IF NOT EXISTS {database}",
    )
    clickhouse_query(
        config, connections,
        connection["CLICKHOUSE_ADMIN_USER"],
        connection["CLICKHOUSE_ADMIN_PASSWORD"],
        (
            f"CREATE USER IF NOT EXISTS {user} "
            f"IDENTIFIED WITH sha256_password BY '{password}' HOST ANY"
        ),
    )
    ensure_clickhouse_grants(config, secrets, connections)
    clickhouse_query(
        config, connections,
        connection["CLICKHOUSE_ADMIN_USER"],
        connection["CLICKHOUSE_ADMIN_PASSWORD"],
        "SYSTEM FLUSH LOGS",
    )
    verify_clickhouse(config, secrets, connections)


def verify_clickhouse(config, secrets, connections):
    body = clickhouse_query(
        config, connections,
        secrets["CLICKHOUSE_USER"],
        secrets["CLICKHOUSE_PASSWORD"],
        "SELECT 1",
        "GET",
    )
    if body.strip() != b"1":
        raise RuntimeFailure("clickhouse_verification_failed", "clickhouse")
    body = clickhouse_query(
        config, connections,
        secrets["CLICKHOUSE_USER"],
        secrets["CLICKHOUSE_PASSWORD"],
        f"SELECT count() FROM system.databases WHERE name = '{secrets['CLICKHOUSE_DATABASE']}'",
        "GET",
    )
    if body.strip() != b"1":
        raise RuntimeFailure("clickhouse_verification_failed", "clickhouse")
    body = clickhouse_query(
        config, connections,
        secrets["CLICKHOUSE_USER"],
        secrets["CLICKHOUSE_PASSWORD"],
        "SELECT count() FROM system.parts",
        "GET",
    )
    if not body.strip().isdigit():
        raise RuntimeFailure("clickhouse_verification_failed", "clickhouse")


def mc_command(connection, config_dir, *arguments):
    return [
        connection["MINIO_MC_BIN"],
        "--config-dir",
        config_dir,
    ] + list(arguments)


def minio_alias(connection, config_dir, alias, access_key, secret_key):
    return run_command(
        mc_command(
            connection, config_dir,
            "alias", "set", alias,
            connection["MINIO_ENDPOINT"], access_key, secret_key,
        ),
        timeout=30,
    )


def initialize_minio(config, secrets, connections):
    connection = connections["minio"]
    with tempfile.TemporaryDirectory(prefix="langfuse-mc-") as config_dir:
        result = minio_alias(
            connection, config_dir, "root",
            connection["MINIO_ROOT_USER"],
            connection["MINIO_ROOT_PASSWORD"],
        )
        if result.returncode != 0:
            raise RuntimeFailure("minio_initialization_failed", "minio")
        result = run_command(
            mc_command(connection, config_dir, "mb", "--ignore-existing", "root/langfuse"),
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeFailure("minio_initialization_failed", "minio")
        user_info = run_command(
            mc_command(
                connection, config_dir, "admin", "user", "info", "root",
                secrets["MINIO_APP_ACCESS_KEY"],
            ),
            timeout=30,
        )
        if user_info.returncode != 0:
            result = run_command(
                mc_command(
                    connection, config_dir, "admin", "user", "add", "root",
                    secrets["MINIO_APP_ACCESS_KEY"],
                    secrets["MINIO_APP_SECRET_KEY"],
                ),
                timeout=30,
            )
            if result.returncode != 0:
                raise RuntimeFailure("minio_initialization_failed", "minio")
        run_command(
            mc_command(
                connection, config_dir, "admin", "policy", "create", "root",
                "langfuse-events", config["minio_policy_file"],
            ),
            timeout=30,
        )
        run_command(
            mc_command(
                connection, config_dir, "admin", "policy", "attach", "root",
                "langfuse-events", "--user",
                secrets["MINIO_APP_ACCESS_KEY"],
            ),
            timeout=30,
        )
    verify_minio(config, secrets, connections)


def verify_minio(config, secrets, connections):
    connection = connections["minio"]
    with tempfile.TemporaryDirectory(prefix="langfuse-mc-") as config_dir:
        result = minio_alias(
            connection, config_dir, "app",
            secrets["MINIO_APP_ACCESS_KEY"],
            secrets["MINIO_APP_SECRET_KEY"],
        )
        if result.returncode != 0:
            raise RuntimeFailure("minio_verification_failed", "minio")
        result = run_command(
            mc_command(connection, config_dir, "stat", "app/langfuse"),
            timeout=30,
        )
        if result.returncode != 0:
            raise RuntimeFailure("minio_verification_failed", "minio")


INITIALIZERS = {
    "postgresql": initialize_postgresql,
    "clickhouse": initialize_clickhouse,
    "minio": initialize_minio,
}

VERIFIERS = {
    "postgresql": verify_postgresql,
    "clickhouse": verify_clickhouse,
    "minio": verify_minio,
}


def verify_initialized(service, config, secrets, connections):
    VERIFIERS[service](config, secrets, connections)


def write_marker(marker, service):
    marker.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps({"service": service, "initialized": True}) + "\n"
    atomic_write(marker, payload, 0o600)


def initialize_once(service, marker, config, secrets):
    marker = Path(marker)
    connections = load_connections(config)
    if marker.exists():
        if service == "clickhouse":
            ensure_clickhouse_grants(config, secrets, connections)
        verify_initialized(service, config, secrets, connections)
        return False
    try:
        globals()[f"initialize_{service}"](config, secrets, connections)
    except RuntimeFailure:
        raise
    except Exception as error:
        raise RuntimeFailure(f"{service}_initialization_failed", service) from error
    verify_initialized(service, config, secrets, connections)
    write_marker(marker, service)
    return True


def check_endpoint(mode, root, timeout=300):
    config = load_config(root)
    deadline = time.monotonic() + timeout
    base = config["base_path"]
    if mode == "http":
        url = (
            f"http://{config['domain']}:{config['http_port']}"
            f"{base}/api/public/health"
        )
        while True:
            try:
                status, _, _ = http_request("GET", url, timeout=5)
                if status == 200:
                    return
                failure = RuntimeFailure("http_endpoint_failed", "caddy")
            except (urllib.error.URLError, OSError) as error:
                failure = RuntimeFailure(
                    "dns_failed" if isinstance(
                        getattr(error, "reason", None), socket.gaierror
                    ) else "http_endpoint_failed",
                    "caddy",
                )
            if time.monotonic() >= deadline:
                raise failure
            time.sleep(2)
    else:
        http_url = (
            f"http://{config['domain']}:{config['http_port']}"
            f"{base}/api/public/health"
        )
        https_url = public_url(config) + "/api/public/health"
        while True:
            failure = None
            try:
                status, _, headers = http_request(
                    "GET", http_url, timeout=5
                )
                location = headers.get("Location", "")
                if status in (301, 308) and location.startswith("https://"):
                    status, _, _ = http_request("GET", https_url, timeout=5)
                    if status == 200:
                        return
                    failure = RuntimeFailure("https_endpoint_failed", "caddy")
                else:
                    failure = RuntimeFailure("acme_not_ready", "caddy")
            except (urllib.error.URLError, OSError) as error:
                reason = getattr(error, "reason", None)
                if isinstance(reason, socket.gaierror):
                    failure = RuntimeFailure("dns_failed", "caddy")
                elif isinstance(reason, Exception) and "SSL" in type(reason).__name__:
                    failure = RuntimeFailure(
                        "https_certificate_failed", "caddy"
                    )
                else:
                    failure = RuntimeFailure("acme_not_ready", "caddy")
            if time.monotonic() >= deadline:
                raise failure
            time.sleep(2)


def probe_all(root):
    config = load_config(root)
    secrets = load_secrets(root)
    connections = load_connections(config)
    results = {}
    for name in PROBES:
        probe(name, config, secrets, connections)
        results[name] = True
    return results


def report_failure(failure):
    print(
        json.dumps({
            "ok": False,
            "service": failure.service or "",
            "error": failure.code,
        }),
        file=sys.stderr,
    )


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="Langfuse application health and initialization helper"
    )
    parser.add_argument(
        "--root", default=str(Path(__file__).resolve().parent)
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    wait_parser = subparsers.add_parser("wait")
    wait_parser.add_argument(
        "service",
        choices=["none", "application-dependencies", "web", "worker"],
    )
    wait_parser.add_argument("--timeout", type=int, default=300)

    probe_parser = subparsers.add_parser("probe")
    probe_parser.add_argument("service", choices=["all"] + list(PROBES))

    subparsers.add_parser("render-env")

    initialize_parser = subparsers.add_parser("initialize")
    initialize_parser.add_argument(
        "service", choices=["postgresql", "clickhouse", "minio"]
    )

    endpoint_parser = subparsers.add_parser("check-endpoint")
    endpoint_parser.add_argument("--mode", choices=["http", "https"], required=True)
    endpoint_parser.add_argument("--timeout", type=int, default=300)
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        if args.command == "wait":
            wait(args.service, args.root, args.timeout)
        elif args.command == "probe":
            if args.service == "all":
                results = probe_all(args.root)
                print(json.dumps({"ok": True, "services": results}))
            else:
                config = load_config(args.root)
                secrets = load_secrets(args.root)
                connections = load_connections(config)
                probe(args.service, config, secrets, connections)
                print(json.dumps({"ok": True, "service": args.service}))
        elif args.command == "render-env":
            print(json.dumps(render_env(args.root)))
        elif args.command == "initialize":
            config = load_config(args.root)
            secrets = load_secrets(args.root)
            marker = marker_path(args.root, args.service)
            changed = initialize_once(
                args.service, marker, config, secrets
            )
            print(json.dumps({
                "ok": True,
                "service": args.service,
                "changed": changed,
            }))
        elif args.command == "check-endpoint":
            check_endpoint(args.mode, args.root, args.timeout)
            print(json.dumps({"ok": True, "mode": args.mode}))
    except RuntimeFailure as failure:
        report_failure(failure)
        return 1
    except Exception:
        print(
            json.dumps({"ok": False, "error": "runtime_internal_error"}),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
