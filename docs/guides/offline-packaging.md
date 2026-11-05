# 离线物料与发布

## 物料来源

组件 `vars.yaml` 是版本、文件名、镜像标签和校验和的唯一记录；
`download.yaml` 决定控制端 `download_dir` 中的布局。下载地址由
[utils/base.sh](../../utils/base.sh) 提供，操作者按环境配置。
准备和下载脚本会将该地址写入库存，单独改库存地址可能被覆盖。

准备阶段及 base 的系统包安装仍可能联网；不能将整个部署流程视为完全离线。
观测组件的安装阶段跳过 `download` 标签后使用控制端已有物料，容器以 `--pull=never` 运行。
容器组件会在目标端再次校验归档、加载镜像并发布到本机 Registry；运行身份由
Registry manifest digest 固定。

## 物料格式

- PostgreSQL、Caddy、Langfuse：直接 gzip 压缩的 `docker save` 输出，交给 `docker load --input`；
  不再套一层包含 `images.tar` 的 tar 包。准备镜像时指定 `linux/amd64`，
  使用 `gzip -n` 去除 gzip 时间戳，最终 SHA-256 按实际归档字节计算。
- Redis：归档根目录包含 `redis-server` 和 `redis-cli`；ClickHouse：根目录包含 `clickhouse`。
  原生二进制须验证目标系统兼容性，归档不能带越界路径或链接。
- MinIO：server 和 mc 两个裸二进制，文件名和校验和见组件变量。
- Langfuse Web 必须使用编译了 `/langfuse` 子路径的镜像；详见 [知识卡](../components/langfuse/langfuse.md)。

现有 [package_artifacts.py](../../tools/langfuse/package_artifacts.py) 仍硬编码旧组件版本和 MinIO 镜像，
不能直接用其输出替代当前组件物料。

重新制包后同步更新受影响组件的归档校验和与发布清单，并验证发布、拉取及运行；
不要将源码包校验和、镜像 ID 或 Registry manifest digest 相互替代，也不要在知识卡复制这些易漂移的值。

## 发布边界

`package.sh` 打包仓库部署文件，离线物料另按 `download_dir` 的布局准备。
文档、测试、Git 元数据和 Python 缓存不随发布包分发。
生成的密钥、应用环境文件、验收状态及物料准备目录不得放进待打包仓库。

```bash
bash tools/verify_release.sh
```

也可传入已有归档路径。校验器检查归档路径和开发资产排除，
不验证外部物料可用性、完整性或服务运行状态。
