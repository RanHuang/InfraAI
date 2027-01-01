# 文档索引

按当前任务选择一篇阅读，需要时再沿文内链接查看代码或关联组件。
部署入口见 [README](../README.md)；版本、物料、变量和 playbook 顺序直接查代码。

## 操作与开发

| 任务 | 文档 |
| --- | --- |
| 修改组件、库存或组件间契约 | [Ansible 约定](guides/ansible-conventions.md) |
| 准备离线物料、检查发布包 | [离线制包](guides/offline-packaging.md) |
| 配置测试环境、验证重部署和 trace | [测试指南](guides/test-environment.md) |
| 在其他 CPU 节点部署 Open WebUI + OpenRouter | [Open WebUI 部署指南](guides/openwebui-deployment.md) |
| 在无 root 的 aarch64 节点手动部署 MariaDB | [MariaDB aarch64 手动部署](guides/mariadb-aarch64-manual-deployment.md) |
| SSH 访问、配置、重建与备份 Open WebUI | [Open WebUI 使用说明](guides/openwebui-usage.md) |
| 审核、取舍和清理文档与测试 | [文档与测试维护](guides/documentation-maintenance.md) |
| 新增组件知识卡 | [最小模板](_template/component.md) |

## 组件维护

| 组件 | 重点 |
| --- | --- |
| [PostgreSQL](components/postgresql/postgresql.md) | 数据目录权限、主版本边界 |
| [MariaDB](components/mariadb/mariadb.md) | 原生依赖、安全初始化、数据版本边界 |
| [MySQL](components/mysql/mysql.md) | aarch64 无 root 脚本部署、端口与 mysqlx 边界 |
| [Redis](components/redis/redis.md) | 队列持久化和内存策略 |
| [ClickHouse](components/clickhouse/clickhouse.md) | SQL 用户存储和应用授权 |
| [MinIO](components/minio/minio.md) | 原生二进制、应用资源归属 |
| [Caddy](components/caddy/caddy.md) | 站点片段、ACME 状态 |
| [Registry](components/registry/registry.md) | 回环访问、离线镜像与 digest 身份 |
| [Langfuse](components/langfuse/langfuse.md) | 同机依赖、子路径镜像、trace 验证 |
| [Pi Agent Trace 上报](components/langfuse/pi-agent-observability.md) | 官方与社区扩展、system prompt 采集与验证 |

其他组件以 `modules/` 中的实现为入口。知识卡只补充操作限制和维护经验；
失效的过程文档直接删除，历史变更从 Git 查阅。
