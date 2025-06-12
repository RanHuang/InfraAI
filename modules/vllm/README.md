# Image
```bash
# vllm-openai
# 拉取镜像
docker pull vllm/vllm-openai:v0.9.0
docker images | grep vllm
# 压缩
docker save vllm/vllm-openai:v0.9.0 -o vllm-openai-v0.9.0.tar
zstd vllm-openai-v0.9.0.tar -o vllm-openai-v0.9.0.tar.zst
# 传输镜像文件
rsync -avz --progress --partial --append vllm-openai-v0.9.0.tar.zst host:/data00/

# 解压加载镜像
zstd -d -c vllm-openai-v0.9.0.tar.zst | docker load

# 解压镜像文件
zstd -d vllm-openai-v0.9.0.tar.zst -o vllm-openai-v0.9.0.tar
# 加载镜像
docker load -i vllm-openai-v0.9.0.tar
```