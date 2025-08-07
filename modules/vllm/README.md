# Image
* https://hub.docker.com/r/vllm/vllm-openai/tags 
```bash
# vllm-openai
# 拉取镜像
docker pull vllm/vllm-openai:v0.10.0
docker images | grep vllm
# 压缩 amd64, arm64
docker save vllm/vllm-openai:v0.10.0 | zstd -o vllm-openai-v0.10.0-amd64.tar.zst

# 传输镜像文件
rsync -avz --progress --partial --append vllm-openai-v0.10.0-amd64.tar.zst host:/data00/

# 解压加载镜像
zstd -d -c vllm-openai-v0.10.0-amd64.tar.zst | docker load
```