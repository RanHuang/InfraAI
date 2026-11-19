import re

DEFAULTS = {
    "tls_enabled": False,
    "external_tls_terminated": False,
    "http_port": 80,
    "https_port": 443,
    "web_port": 3000,
    "worker_port": 3030,
    "postgres_port": 5432,
    "redis_port": 6380,
    "clickhouse_http_port": 8123,
    "clickhouse_native_port": 19000,
    "minio_api_port": 9000,
    "minio_console_port": 9001,
}

HOSTNAME_PATTERN = re.compile(
    r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?"
)


def normalize_langfuse(conf):
    nodes = conf.get("nodes")
    if (not isinstance(nodes, list) or len(nodes) != 1
            or not isinstance(nodes[0], str) or not nodes[0].strip()
            or any(character.isspace() for character in nodes[0])):
        raise ValueError("langfuse requires exactly one runtime node")
    supplied = conf.get("langfuse")
    if not isinstance(supplied, dict):
        raise ValueError("langfuse must be a mapping")
    unknown = set(supplied) - set(DEFAULTS) - {"domain"}
    if unknown:
        raise ValueError(
            "unknown langfuse settings: " + ",".join(sorted(unknown))
        )
    result = {**DEFAULTS, **supplied}
    domain = result.get("domain")
    if (not isinstance(domain, str) or len(domain) > 253
            or not HOSTNAME_PATTERN.fullmatch(domain)
            or any(not label or len(label) > 63
                   or label.startswith("-") or label.endswith("-")
                   for label in domain.split("."))):
        raise ValueError(
            "langfuse.domain must be a hostname without scheme or port"
        )
    if type(result["tls_enabled"]) is not bool:
        raise ValueError("langfuse.tls_enabled must be a YAML boolean")
    if type(result["external_tls_terminated"]) is not bool:
        raise ValueError(
            "langfuse.external_tls_terminated must be a YAML boolean"
        )
    ports = []
    for key in DEFAULTS:
        if key.endswith("_port"):
            value = result[key]
            if type(value) is not int or not 1 <= value <= 65535:
                raise ValueError(
                    f"langfuse.{key} must be an integer in 1..65535"
                )
            ports.append(value)
    if len(set(ports)) != len(ports):
        raise ValueError("langfuse ports must be distinct")
    return nodes, result
