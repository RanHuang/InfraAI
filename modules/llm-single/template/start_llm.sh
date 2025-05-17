#!/bin/bash
##
# 启动 Large Language Model
##
set -euo pipefail

ModelName={{model_name}}
VllmImage={{vllm_image}}

docker run --runtime nvidia --gpus all \
    -v /data00/models:/data/models:ro \
    -p {{llm_serve_port}}:8000 \
    --ipc=host \
    $VllmImage \
    --model /data/models/$ModelName \
    --served-model-name llm \
    --dtype half \
    --tensor-parallel-size 1 \
    --pipeline-parallel-size 1 \
    --gpu-memory-utilization 0.8 \
    --max-model-len 3000 \
    --disable-log-requests
