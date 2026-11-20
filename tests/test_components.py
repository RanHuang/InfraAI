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


def test_registry_uses_available_versioned_archives():
    values = module_vars("registry")
    assert values["registry_version"] == "3.1.2"
    assert values["registry_pkg_x86_64"] == (
        "registry_{{registry_version}}_linux_amd64.tar.gz"
    )
    assert values["registry_pkg_aarch64"] == (
        "registry_{{registry_version}}_linux_arm64.tar.gz"
    )


def test_registry_is_enabled_immediately_after_docker():
    enabled = [
        line.strip()
        for line in (ROOT / "modules.list").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert enabled[enabled.index("docker") + 1] == "registry"


def test_qdrant_uses_verified_available_archive():
    values = module_vars("qdrant")
    assert values["qdrant_version"] == "1.20.0"
    assert values["qdrant_pkg"] == "qdrant-x86_64-unknown-linux-musl.tar.gz"
    assert re.fullmatch(r"[0-9a-f]{64}", values["qdrant_pkg_sha256"])
    download_tasks = yaml.safe_load(
        (MODULES / "qdrant" / "download.yaml").read_text()
    )[0]["tasks"]
    download_task = next(
        task for task in download_tasks
        if task["name"] == "Download qdrant packages"
    )
    assert download_task["get_url"]["checksum"] == "sha256:{{qdrant_pkg_sha256}}"
    assert download_task["get_url"]["validate_certs"] is True


def test_registry_and_qdrant_data_directories_are_privileged_and_writable():
    expected_tasks = (
        ("registry", "install_registry.yaml", "Create data directory for registry"),
        ("qdrant", "install_qdrant.yaml", "Create directory for qdrant"),
    )
    for module, playbook, task_name in expected_tasks:
        tasks = yaml.safe_load((MODULES / module / playbook).read_text())[0]["tasks"]
        task = next(item for item in tasks if item["name"] == task_name)
        assert task["become"] is True
        if module == "registry":
            assert task["file"]["owner"] == "root"
            assert task["file"]["group"] == "root"
            assert task["file"]["mode"] == "0700"
        else:
            assert task["file"]["owner"] == "{{ansible_user}}"
            assert task["file"]["group"] == "{{ansible_user}}"


def test_registry_is_a_loopback_authenticated_service():
    config = (MODULES / "registry" / "template" / "config.yml").read_text()
    start = (MODULES / "registry" / "template" / "start.sh").read_text()
    assert "addr: 127.0.0.1:{{ registry_port }}" in config
    assert "delete:" not in config
    assert "debug:" not in config
    assert "REGISTRY_STORAGE_DELETE_ENABLED" not in start


def test_registry_credentials_are_not_passed_on_a_command_line():
    login = (MODULES / "registry" / "login_registry.yaml").read_text()
    password = (MODULES / "registry" / "install_htpasswd.yaml").read_text()
    assert "--password-stdin" in login
    assert "no_log: true" in login
    assert "no_log: true" in password


def test_registry_preflight_and_health_check_enforce_native_contract():
    pre_check = (MODULES / "registry" / "pre_check.yaml").read_text()
    docker_client = (MODULES / "registry" / "configure_docker_client.yaml").read_text()
    post_check = (MODULES / "registry" / "post_check.yaml").read_text()
    assert "registry_requires_one_colocated_docker_node" in pre_check
    assert "registry_endpoint" in docker_client
    assert "registry_pkg_sha256" in pre_check
    assert "htpasswd_pkg_sha256" in pre_check
    assert "status_code: 401" in post_check
    assert "force_basic_auth: true" in post_check


def test_registry_uninstall_preserves_data_unless_explicitly_purged():
    uninstall = (MODULES / "registry" / "uninstall.yaml").read_text()
    assert "registry_purge_data" in uninstall
    assert "when: registry_purge_data | bool" in uninstall


def test_registry_uninstall_removes_root_owned_paths_with_privilege_escalation():
    uninstall = (MODULES / "registry" / "uninstall.yaml").read_text()
    runtime = uninstall.split(
        "- name: Delete Registry runtime files", 1
    )[1].split(
        "- name: Delete Registry data only when explicitly requested", 1
    )[0]
    data = uninstall.split(
        "- name: Delete Registry data only when explicitly requested", 1
    )[1]
    assert "become: true" in runtime
    assert "become: true" in data


def test_base_iptables_check_is_strict_by_default_and_can_be_overridden():
    check = (MODULES / "base" / "pre" / "check_network.yaml").read_text()
    assert "base_check_iptables | default(true) | bool" in check
    assert 'iptables_rules.stdout.find("DROP") != -1' in check


def test_prepare_requires_an_existing_deployment_owned_data_root():
    prepare = (ROOT / "prepare.sh").read_text()
    assert 'LAST_DATA_DIR=$(yq eval' in prepare
    assert 'if [ ! -d "$LAST_DATA_DIR" ]; then' in prepare
    assert 'if [ ! -O "$LAST_DATA_DIR" ] || [ ! -w "$LAST_DATA_DIR" ]; then' in prepare
    assert 'sudo mkdir -pv $DOWNLOAD_PACKAGES_DIR' not in prepare


def test_registry_deployment_no_longer_mutates_etc_hosts():
    deploy = (MODULES / "registry" / "deploy.yaml").read_text()
    assert "set_registry_host.yaml" not in deploy
    assert not (MODULES / "registry" / "set_registry_host.yaml").exists()


def test_docker_config_can_be_migrated_after_initial_install():
    docker_tasks = (MODULES / "docker" / "common" / "docker_predo.yaml").read_text()
    daemon = (MODULES / "docker" / "common" / "template" / "daemon.json").read_text()
    assert "Refresh daemon.json for Registry client" in docker_tasks
    assert "registry_endpoint" in daemon


def test_container_components_import_shared_image_preparation():
    for component in ("postgresql", "caddy", "langfuse"):
        install = (MODULES / component / "install.yaml").read_text()
        assert "../common/image_prepare.yaml" in install
        assert (MODULES / component / "release-manifest.json").exists()


def test_container_start_scripts_require_digest_references():
    for component, template in (
        ("postgresql", "start.sh.j2"),
        ("caddy", "start.sh.j2"),
        ("langfuse", "container-start.sh.j2"),
    ):
        text = (MODULES / component / "template" / template).read_text()
        assert "@sha256:" in text
        assert "--pull=never" in text


def test_python_component_uses_canonical_name():
    modules_list = (ROOT / "modules.list").read_text()
    assert "#python\n" in modules_list
    assert "python_base" not in modules_list
    assert (MODULES / "python").is_dir()
    assert not (MODULES / "python_base").exists()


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
