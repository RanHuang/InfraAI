#!/bin/bash
##
# 启动 embedding model
##
set -euo pipefail

ModelName={{model_name}}
VllmImage={{vllm_image}}

docker run --runtime nvidia --gpus all \
    -v /data00/models:/data/models:ro \
    -p {{embedding_serve_port}}:8000 \
    --ipc=host \
    $VllmImage \
    --model /data/models/$ModelName \
    --served-model-name embed \
    --dtype auto \
    --trust-remote-code \
    --enable-prefix-caching \
    --gpu-memory-utilization 0.9 \
    --task embed \
    --disable-log-requests
