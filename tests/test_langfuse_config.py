from pathlib import Path

import pytest
import yaml

from config import configure as configure_module
from config import conf_ansible as conf_ansible_module
from config.conf_ansible import ConfAnsibleInventory
from config.langfuse import DEFAULTS, normalize_langfuse


def test_default_http_and_single_node():
    nodes, settings = normalize_langfuse({
        "nodes": ["test-node"],
        "langfuse": {"domain": "runtime.example.test"},
    })
    assert nodes == ["test-node"]
    assert settings["tls_enabled"] is False
    assert settings["redis_port"] == 6380
    assert settings["clickhouse_native_port"] == 19000
    assert settings["http_port"] == 80
    assert settings["web_port"] == 3000
    assert settings["worker_port"] == 3030


@pytest.mark.parametrize("nodes", [[], ["one", "two"]])
def test_rejects_invalid_node_count(nodes):
    with pytest.raises(ValueError, match="exactly one"):
        normalize_langfuse({
            "nodes": nodes, "langfuse": {"domain": "runtime.example.test"}
        })


@pytest.mark.parametrize("value", ["false", 0, None])
def test_tls_requires_yaml_boolean(value):
    with pytest.raises(ValueError, match="tls_enabled"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {"domain": "runtime.example.test", "tls_enabled": value},
        })


@pytest.mark.parametrize("value", ["true", 1, None])
def test_external_tls_termination_requires_yaml_boolean(value):
    with pytest.raises(ValueError, match="external_tls_terminated"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {
                "domain": "runtime.example.test",
                "external_tls_terminated": value,
            },
        })


def test_external_tls_termination_keeps_caddy_http(tmp_path, monkeypatch):
    configure = _configure(tmp_path, monkeypatch, {
        "nodes": ["10.0.0.5"],
        "dirs": ["/data"],
        "langfuse": {
            "domain": "runtime.example.test",
            "external_tls_terminated": True,
        },
    })
    configure.run("langfuse")

    values = yaml.safe_load(
        (tmp_path / "ansible" / "inventory" / "vars.yaml").read_text()
    )
    assert values["all"]["langfuse_settings"]["external_tls_terminated"] is True
    assert values["all"]["caddy_tls_enabled"] is False


@pytest.mark.parametrize(
    "domain", ["", "http://example.test", "a/b", "x\nz", "-bad.example.test"]
)
def test_rejects_invalid_domain(domain):
    with pytest.raises(ValueError, match="domain"):
        normalize_langfuse({
            "nodes": ["test-node"], "langfuse": {"domain": domain}
        })


@pytest.mark.parametrize("nodes", [[42], [""], ["has space"]])
def test_rejects_invalid_node_types(nodes):
    with pytest.raises(ValueError, match="exactly one"):
        normalize_langfuse({
            "nodes": nodes, "langfuse": {"domain": "runtime.example.test"}
        })


@pytest.mark.parametrize("supplied", [None, [], "langfuse"])
def test_rejects_non_mapping_settings(supplied):
    with pytest.raises(ValueError, match="mapping"):
        normalize_langfuse({
            "nodes": ["test-node"], "langfuse": supplied
        })


def test_rejects_unknown_settings():
    with pytest.raises(ValueError, match="unknown langfuse settings"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {
                "domain": "runtime.example.test",
                "password": "not-a-setting",
            },
        })


@pytest.mark.parametrize("port", [0, 65536, -1])
def test_rejects_port_range(port):
    with pytest.raises(ValueError, match="1..65535"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {"domain": "runtime.example.test", "web_port": port},
        })


@pytest.mark.parametrize("port", [True, "3000", 3000.0])
def test_rejects_non_integer_ports(port):
    with pytest.raises(ValueError, match="1..65535"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {"domain": "runtime.example.test", "web_port": port},
        })


def test_rejects_duplicate_ports():
    with pytest.raises(ValueError, match="distinct"):
        normalize_langfuse({
            "nodes": ["test-node"],
            "langfuse": {
                "domain": "runtime.example.test",
                "web_port": 3000,
                "worker_port": 3000,
            },
        })


def test_defaults_are_not_mutated():
    before = dict(DEFAULTS)
    normalize_langfuse({
        "nodes": ["test-node"],
        "langfuse": {"domain": "runtime.example.test"},
    })
    assert DEFAULTS == before


def _write_inventory(root, data_dirs):
    (root / "ansible" / "inventory" / "hosts").mkdir(parents=True)
    (root / "ansible" / "inventory" / "vars.yaml").write_text(
        "all:\n  data_dirs: {}\n".format(data_dirs), encoding="utf-8"
    )


def _configure(tmp_path, monkeypatch, conf):
    _write_inventory(tmp_path, conf.get("dirs", ["/data"]))

    class TemporaryInventory(ConfAnsibleInventory):
        def __init__(self):
            super().__init__(root_path=str(tmp_path))

    monkeypatch.setattr(
        configure_module.GlobalConf, "get_map", staticmethod(lambda: conf)
    )
    monkeypatch.setattr(
        configure_module, "ConfAnsibleInventory", TemporaryInventory
    )
    monkeypatch.setattr(
        conf_ansible_module, "ConfAnsibleInventory", TemporaryInventory
    )
    return configure_module.ConfigureAnsibleInventory()


def test_config_writes_single_node_and_settings(tmp_path, monkeypatch):
    configure = _configure(tmp_path, monkeypatch, {
        "nodes": ["10.0.0.5"],
        "dirs": ["/data"],
        "langfuse": {
            "domain": "runtime.example.test",
            "http_port": 8080,
            "redis_port": 6381,
        },
    })
    configure.run("langfuse")

    hosts = (
        tmp_path / "ansible" / "inventory" / "hosts" / "langfuse"
    ).read_text(encoding="utf-8")
    assert hosts.strip() == "10.0.0.5"
    values = yaml.safe_load(
        (tmp_path / "ansible" / "inventory" / "vars.yaml").read_text()
    )
    settings = values["all"]["langfuse_settings"]
    assert settings["domain"] == "runtime.example.test"
    assert settings["http_port"] == 8080
    assert settings["redis_port"] == 6381
    assert settings["tls_enabled"] is False
    assert values["all"]["caddy_http_port"] == 8080
    assert values["all"]["caddy_https_port"] == 443
    assert values["all"]["caddy_tls_enabled"] is False


def test_config_reentry_is_stable_and_secret_free(tmp_path, monkeypatch):
    configure = _configure(tmp_path, monkeypatch, {
        "nodes": ["10.0.0.5"],
        "dirs": ["/data"],
        "langfuse": {"domain": "runtime.example.test"},
    })
    configure.run("langfuse")
    first = (
        tmp_path / "ansible" / "inventory" / "vars.yaml"
    ).read_text(encoding="utf-8")
    configure.run("langfuse")
    second = (
        tmp_path / "ansible" / "inventory" / "vars.yaml"
    ).read_text(encoding="utf-8")
    assert first == second
    assert "password" not in second.lower()
    assert "secret" not in second.lower()


def test_config_applies_changed_domain_and_ports(tmp_path, monkeypatch):
    conf = {
        "nodes": ["10.0.0.5"],
        "dirs": ["/data"],
        "langfuse": {"domain": "runtime.example.test"},
    }
    configure = _configure(tmp_path, monkeypatch, conf)
    configure.run("langfuse")
    conf["langfuse"] = {"domain": "second.example.test", "http_port": 8080}
    configure.run("langfuse")
    values = yaml.safe_load(
        (tmp_path / "ansible" / "inventory" / "vars.yaml").read_text()
    )
    settings = values["all"]["langfuse_settings"]
    assert settings["domain"] == "second.example.test"
    assert settings["http_port"] == 8080
    assert values["all"]["caddy_http_port"] == 8080


def test_config_rejects_missing_data_directories(tmp_path, monkeypatch):
    configure = _configure(tmp_path, monkeypatch, {
        "nodes": ["10.0.0.5"],
        "dirs": [],
        "langfuse": {"domain": "runtime.example.test"},
    })
    with pytest.raises(ValueError, match="data directory"):
        configure.run("langfuse")
    hosts = tmp_path / "ansible" / "inventory" / "hosts" / "langfuse"
    assert not hosts.exists()


def test_config_rejects_zero_or_multiple_nodes(tmp_path, monkeypatch):
    configure = _configure(tmp_path, monkeypatch, {
        "nodes": ["10.0.0.5", "10.0.0.6"],
        "dirs": ["/data"],
        "langfuse": {"domain": "runtime.example.test"},
    })
    with pytest.raises(ValueError, match="exactly one"):
        configure.run("langfuse")


def test_inventory_vars_defaults_match_config_defaults():
    root = Path(__file__).resolve().parents[1]
    values = yaml.safe_load(
        (root / "ansible" / "inventory" / "vars" / "langfuse.yaml").read_text()
    )
    assert values["langfuse_defaults"] == DEFAULTS


def test_conf_yaml_contains_only_placeholder_domain():
    root = Path(__file__).resolve().parents[1]
    values = yaml.safe_load((root / "conf.yaml").read_text())
    assert values["langfuse"]["domain"] == ""
    assert values["langfuse"]["tls_enabled"] is False
