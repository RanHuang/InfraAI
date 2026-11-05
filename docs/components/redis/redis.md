# Redis

提供独立的缓存和队列服务；使用原生二进制。
[参数与物料](../../../modules/redis/vars.yaml) ·
[部署入口](../../../modules/redis/deploy.yaml) ·
[后检](../../../modules/redis/post_check.yaml)

## 维护要点

- Langfuse 的 BullMQ 队列依赖 `appendonly yes` 和 `maxmemory-policy noeviction`。
  不应按普通缓存的淘汰策略调整；达到内存上限时需处理容量问题，避免丢弃队列键。
- 凭据保存在独立配置目录，消费者从稳定 home 下的 `connection.env` 获取同机连接。
  更换版本目录时保留配置、数据和密钥，并验证数据兼容性。
- 后检不仅检查进程，还检查认证 PING、持久化和淘汰策略。
- [卸载](../../../modules/redis/uninstall.yaml) 默认不执行，启用后移除 unit，
  保留二进制、配置、数据、密钥和日志。
