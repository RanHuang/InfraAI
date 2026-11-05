# ClickHouse

提供独立的分析存储服务；使用原生静态二进制。
[参数与物料](../../../modules/clickhouse/vars.yaml) ·
[部署入口](../../../modules/clickhouse/deploy.yaml) ·
[后检](../../../modules/clickhouse/post_check.yaml)

## 维护要点

- XML 管理员用户与 SQL 管理的应用用户使用不同存储。
  [服务配置](../../../modules/clickhouse/template/config.xml.j2) 必须保留可写的
  `user_directories.local_directory`；缺失时 `CREATE USER` 会报
  `ACCESS_STORAGE_FOR_INSERTION_NOT_FOUND`。
- `connection.env` 提供同机管理员连接，消费者自行建库、建用户。
  Langfuse 授权还包括 `system.query_log`、`system.parts`；仅授权应用库不足以运行其 Worker。
- 后检检查 HTTP、认证原生查询及 query_log，应用用户授权另由消费者初始化验证。
- 更换二进制前验证数据兼容性；[卸载](../../../modules/clickhouse/uninstall.yaml) 默认不执行，
  启用后移除 unit，保留数据、配置、凭据及二进制。
