#!/bin/bash
##
# 启动Qdrant服务
##
set -euo pipefail

cd {{ qdrant_home }}
{{ qdrant_home }}/qdrant \
    --config-path {{ qdrant_home }}/config.yaml \
{% if inventory_hostname == groups.qdrant[0]  %}
    --uri 'http://{{ groups.qdrant[0] }}:{{ qdrant_http_port + 2 }}'
{% else %}
    --bootstrap 'http://{{ groups.qdrant[0] }}:{{ qdrant_http_port + 2 }}'
{% endif %}
