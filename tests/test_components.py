import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / "modules"

ARTIFACTS = {
    "postgresql": ("postgresql_pkg", "postgresql_sha256"),
    "redis": ("redis_pkg", "redis_sha256"),
    "clickhouse": ("clickhouse_pkg", "clickhouse_sha256"),
    "caddy": ("caddy_pkg", "caddy_sha256"),
    "langfuse": ("langfuse_pkg", "langfuse_sha256"),
}

DEPLOY_ORDER = {
    "postgresql": ["download.yaml", "pre_check.yaml", "install.yaml", "post_check.yaml"],
    "redis": ["download.yaml", "pre_check.yaml", "install.yaml", "post_check.yaml"],
    "clickhouse": ["download.yaml", "pre_check.yaml", "install.yaml", "post_check.yaml"],
    "minio": ["download.yaml", "pre_check.yaml", "install.yaml", "post_check.yaml"],
    "caddy": ["download.yaml", "pre_check.yaml", "install.yaml", "post_check.yaml"],
    "langfuse": [
        "download.yaml", "pre_check.yaml", "install.yaml", "initialize.yaml",
        "start_langfuse.yaml", "post_check.yaml",
    ],
}


def module_vars(name):
    return yaml.safe_load((MODULES / name / "vars.yaml").read_text())


def test_docker_data_directory_is_created_with_privilege_escalation():
    tasks = yaml.safe_load(
        (MODULES / "docker" / "common" / "docker_predo.yaml").read_text()
    )
    docker_lib_task = next(
        task for task in tasks[1]["block"]
        if task["name"] == "Ensure directories for docker lib exist."
    )
    assert docker_lib_task["become"] is True


def test_artifacts_are_pinned_with_real_checksums():
    for name, (filename_key, checksum_key) in ARTIFACTS.items():
        values = module_vars(name)
        filename = values[filename_key]
        checksum = values[checksum_key]
        assert isinstance(filename, str) and filename
        assert re.fullmatch(r"[0-9a-f]{64}", checksum), name
        download = (MODULES / name / "download.yaml").read_text()
        assert filename_key in download
        assert checksum_key in download
        assert "validate_certs: true" in download


def test_minio_uses_native_binaries_with_checksums():
    values = module_vars("minio")
    assert values["minio_server_pkg"].startswith("minio.RELEASE.")
    assert values["minio_client_pkg"].startswith("mc.RELEASE.")
    for key in ("minio_server_sha256", "minio_client_sha256"):
        assert re.fullmatch(r"[0-9a-f]{64}", values[key])
    download = (MODULES / "minio" / "download.yaml").read_text()
    assert "minio_server_sha256" in download
    assert "minio_client_sha256" in download


def test_deploy_import_order():
    for name, expected in DEPLOY_ORDER.items():
        plays = yaml.safe_load((MODULES / name / "deploy.yaml").read_text())
        assert [play["import_playbook"] for play in plays] == expected, name


def test_langfuse_contains_only_application_assets():
    module = MODULES / "langfuse"
    assert not (module / "start_dependencies.yaml").exists()
    assert not (module / "template" / "redis.conf.j2").exists()
    assert not (module / "template" / "clickhouse-config.xml.j2").exists()
    assert not (module / "files" / "minio-init.sh").exists()
    values = module_vars("langfuse")
    for bundled_key in (
        "postgresql_pkg", "redis_pkg", "clickhouse_pkg", "minio_server_pkg",
    ):
        assert bundled_key not in values
    assert values["langfuse_base_path"] == "/langfuse"


def test_dependency_contracts_are_declared():
    values = module_vars("langfuse")
    for key in (
        "langfuse_postgresql_connection",
        "langfuse_redis_connection",
        "langfuse_clickhouse_connection",
        "langfuse_minio_connection",
    ):
        assert "connection.env" in values[key]


def test_native_component_secrets_use_dedicated_directories():
    redis = module_vars("redis")
    minio = module_vars("minio")
    clickhouse = module_vars("clickhouse")
    assert redis["redis_config_dir"].endswith("/redis-config")
    assert redis["redis_secrets_file"] == "{{ redis_config_dir }}/secrets.env"
    assert redis["redis_connection_file"] == "{{ redis_home }}/connection.env"
    assert minio["minio_secrets_dir"].endswith("/minio-secrets")
    assert minio["minio_secrets_file"] == "{{ minio_secrets_dir }}/secrets.env"
    assert minio["minio_connection_file"] == "{{ minio_home }}/connection.env"
    assert clickhouse["clickhouse_secrets_dir"].endswith("/clickhouse-secrets")
    assert clickhouse["clickhouse_secrets_file"] == (
        "{{ clickhouse_secrets_dir }}/secrets.env"
    )
    assert clickhouse["clickhouse_connection_file"] == (
        "{{ clickhouse_home }}/connection.env"
    )


def test_uninstall_paths_do_not_remove_persistent_data():
    for name in DEPLOY_ORDER:
        text = (MODULES / name / "uninstall.yaml").read_text()
        assert "enable_uninstall" in text
        assert "state: absent" in text
        assert f"{name}_data_dir" not in text
        assert "secrets.env" not in text


def test_services_use_independent_units_and_expected_names():
    expected = {
        "postgresql": "postgresql.service",
        "redis": "redis.service",
        "clickhouse": "clickhouse.service",
        "minio": "minio.service",
        "caddy": "caddy.service",
        "langfuse": "langfuse-web.service",
    }
    for name, unit in expected.items():
        values = module_vars(name)
        assert any(
            value == unit for key, value in values.items() if key.endswith("_unit")
        ), name
