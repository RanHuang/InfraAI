# Langfuse

提供 Web/Worker 观测应用，依赖独立的 PostgreSQL、Redis、ClickHouse、MinIO 和 Caddy。
[参数与镜像](../../../modules/langfuse/vars.yaml) ·
[部署入口](../../../modules/langfuse/deploy.yaml) ·
[后检](../../../modules/langfuse/post_check.yaml)

## 部署限制

- 只允许一个 Linux `x86_64` 节点。依赖契约使用回环地址，所有服务必须与应用同机部署。
  先部署依赖组件；Langfuse 在目标端读取四份 `connection.env`，不管理依赖服务。
- 浏览器/API 入口固定为 `/langfuse`。Web 镜像须在构建时设置
  `NEXT_PUBLIC_BASE_PATH=/langfuse`，运行时设置环境变量不能替代这一步。
- Langfuse 只消费依赖端口；调整依赖服务使用各自组件变量。
  入口端口/TLS 改动需同步 Caddy 全局配置及站点片段。
- 当前启用 v4 observation API 的预览迁移开关，trace 后检依赖该 API；
  更换版本时核对上游支持和数据迁移，不能将镜像降级视为数据回滚。
- Web 和 Worker 镜像必须一同发布到本机 Registry，并以各自 digest 启动；
  任一镜像准备失败时不应切换应用。

## 初始化与恢复

应用持有自己的数据库/ClickHouse 用户、MinIO 用户和 bucket，
初始化及所需授权见 [runtime.py](../../../modules/langfuse/files/runtime.py)。
管理员凭据仍属于依赖组件；应用密钥首次在目标端生成并复用，不能通过删除 `secrets.env` 重试。

依赖缺失或不健康时先修复对应组件，再重新执行 Langfuse playbook。
初始化标记存在时仍会验证资源，标记不是跳过健康检查的依据。
后检通过 Caddy 写入并读取根/子 span；状态复用及新写入验收见 [测试指南](../../guides/test-environment.md)。

[卸载](../../../modules/langfuse/uninstall.yaml) 默认不执行，启用后移除 Web/Worker unit、
容器和站点片段，保留配置、密钥、缓存及依赖数据。升级前另行备份和验证 PostgreSQL、
ClickHouse、MinIO 数据；工程没有自动备份、迁移回滚或恢复流程。
