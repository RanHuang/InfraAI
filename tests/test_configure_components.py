from unittest.mock import patch

from config.configure import ConfigureAnsibleInventory


def test_qdrant_mapping_writes_all_configured_nodes():
    with patch(
        "config.configure.GlobalConf.get_map",
        return_value={"nodes": [], "dirs": ["/data00"]},
    ), patch("config.configure.ConfAnsibleInventory") as inventory_class:
        configure = ConfigureAnsibleInventory()
        nodes = ["192.0.2.10"]

        configure.run("qdrant", nodes)

    inventory_class.return_value.write_ansible_hosts.assert_called_once_with(
        "qdrant", nodes
    )


def test_registry_mapping_requires_one_node_and_writes_it():
    with patch(
        "config.configure.GlobalConf.get_map",
        return_value={"nodes": ["192.0.2.10"], "dirs": ["/data00"]},
    ), patch("config.configure.ConfAnsibleInventory") as inventory_class:
        configure = ConfigureAnsibleInventory()
        configure.run("registry")

    inventory_class.return_value.write_ansible_hosts.assert_called_once_with(
        "registry", ["192.0.2.10"]
    )
