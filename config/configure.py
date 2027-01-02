#!/usr/bin/python3
# -*- coding: utf-8 -*-

import argparse
import getpass
import socket
from config import DEPLOY_ROOT_PATH
from config.logger import logger
from config.load_conf import GlobalConf
from config.conf_ansible import ConfAnsibleInventory
from config.langfuse import normalize_langfuse


class ConfigureAnsibleInventory:

    def __init__(self):
        # 读取conf file
        self.conf_map = GlobalConf.get_map()
        # 
        self.conf_inventory = ConfAnsibleInventory()
        # 组件配置方法映射
        self.component_methods = {
            "base": self._config_base,
            "docker": self._config_docker,
            "registry": self._config_registry,
            "langfuse": self._config_langfuse,
        }
        for component in (
            "postgresql", "mariadb", "mysql", "redis", "clickhouse", "minio", "caddy", "qdrant",
        ):
            self.component_methods[component] = self._config_component_hosts(
                component
            )

    def _config_base(self, nodes, kwargs=None):
        """
        配置全局 node hosts 和 ansible vars
        """
        # 配置ansible hosts
        all_nodes = nodes
        logger.info(f"Write all deploy nodes to ansible host[nodes] - {all_nodes}")
        self.conf_inventory.write_ansible_hosts("nodes", all_nodes)
        # 配置ansible vars
        ansible_vars_map = ConfAnsibleInventory.get_vars_map()
        logger.info("ansible vars: {}".format(ansible_vars_map))
        ansible_vars_map["all"]["data_dirs"] = self.conf_map["dirs"]
        ansible_vars_map["all"]['ansible_user'] = getpass.getuser()
        ConfAnsibleInventory.write_vars_map(ansible_vars_map)

    def _config_docker(self, nodes, kwargs=None):
        docker_nodes = nodes
        logger.info(f"Write nodes to ansible host[docker] - {docker_nodes}")
        self.conf_inventory.write_ansible_hosts("docker", docker_nodes)

    def _config_registry(self, nodes, kwargs=None):
        """
        Configure the loopback Registry on the single Docker runtime node.
        """
        if len(nodes) != 1:
            raise ValueError("registry requires exactly one Docker runtime node")
        logger.info(f"Write nodes to ansible host[registry] - {nodes[0]}")
        self.conf_inventory.write_ansible_hosts('registry', nodes)

    def _config_component_hosts(self, component):
        def configure(nodes, kwargs=None):
            logger.info(f"Write nodes to ansible host[{component}] - {nodes}")
            self.conf_inventory.write_ansible_hosts(component, nodes)
        return configure

    def _config_langfuse(self, nodes, kwargs=None):
        """
        配置单节点 Langfuse 运行时 inventory
        """
        if not self.conf_map.get("dirs"):
            raise ValueError("langfuse requires at least one data directory")
        source = dict(self.conf_map)
        source["nodes"] = nodes
        runtime_nodes, settings = normalize_langfuse(source)
        values = ConfAnsibleInventory.get_vars_map()
        shared = values.setdefault("all", {})
        shared["langfuse_settings"] = settings
        shared["caddy_http_port"] = settings["http_port"]
        shared["caddy_https_port"] = settings["https_port"]
        shared["caddy_tls_enabled"] = settings["tls_enabled"]
        self.conf_inventory.write_ansible_hosts("langfuse", runtime_nodes)
        ConfAnsibleInventory.write_vars_map(values)

    def run(self, component, candidate_nodes=None, kwargs=None):
        if candidate_nodes is None:
            candidate_nodes = self.conf_map["nodes"]
        method = self.component_methods[component]
        method(candidate_nodes, kwargs)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Configure ansible inventory hosts and vars')
    parser.add_argument('-c', '--component', type=str, default=None, help='component name')
    args = parser.parse_args()
    component = args.component

    logger.info(f"Deploy root path: {DEPLOY_ROOT_PATH}")
    logger.info("**************Configure ansible inventory hosts and vars*****************")
    configure_inventory = ConfigureAnsibleInventory()
    
    if component is None:
        candidate_nodes = configure_inventory.conf_map["nodes"]
        for item in configure_inventory.component_methods:
            method = configure_inventory.component_methods[item]
            method(candidate_nodes)
    else:
        if component in configure_inventory.component_methods:
            configure_inventory.run(component)
        else:
            logger.warning(f"Component {component} is not supported configuration")
