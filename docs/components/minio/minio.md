# MinIO

提供独立的 S3 对象存储；server 和 mc 都使用原生二进制。
[参数与物料](../../../modules/minio/vars.yaml) ·
[部署入口](../../../modules/minio/deploy.yaml) ·
[后检](../../../modules/minio/post_check.yaml)

## 维护要点

- 组件管理 root 凭据，通过 `connection.env` 发布同机连接；应用自行创建 bucket、用户和策略。
  Langfuse 的应用资源由 Langfuse 初始化，不能用 MinIO 服务健康代替应用授权验证。
- `minio.env` 必须可被服务组读取，同时保留 root 密钥文件的受限权限。
  更换二进制时保留数据、配置和凭据，验证 server/mc 兼容性。
- 后检包含就绪接口和认证 `mc admin info`，可区分服务启动与凭据问题。
- [卸载](../../../modules/minio/uninstall.yaml) 默认不执行，启用后移除 unit，
  保留数据、凭据、配置和二进制。
