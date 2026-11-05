# Ansible 约定

## 修改入口

- 单个组件：从 `modules/<组件>/deploy.yaml` 的静态导入查看生命周期；参数和物料查同目录 `vars.yaml`。
- 配置生成：[config/configure.py](../../config/configure.py) 将 `conf.yaml` 映射到
  `ansible/inventory/`；[ansible/gen.py](../../ansible/gen.py) 合并为 `ansible/inventory.yaml`。
- 启用顺序与断点行为：查 [modules.list](../../modules.list)、
  [download.sh](../../download.sh) 和 [install.sh](../../install.sh)。

修改源配置后重新生成库存，避免只修改随后会被覆盖的生成文件。
`conf.yaml` 只映射配置代码支持的字段，不是所有组件变量的统一入口。
Langfuse 映射入口及 Web/Worker 设置；依赖服务端口由各组件变量决定，
修改 `conf.yaml` 中的 `postgres_port` 等字段不会改变依赖服务监听端口。

## 组件约束

- 生命周期用 `import_playbook` 明确排序；每个 play 自行加载所需变量。
- Handler 只在所属 play 内生效，不依赖其他 play 的 handler；重启只针对受影响的服务。
- 有独立下载阶段的组件将下载任务标记为 `download`，安装可用 `--skip-tags download`。
- 必需目标组在 localhost play 中检查，避免空组静默跳过全部目标任务。
- 变更时保留持久数据和已有密钥，并更新受影响知识卡中的必要限制或维护经验。

## 组件间契约

PostgreSQL、Redis、ClickHouse、MinIO 各自管理服务、管理员凭据和 `connection.env`。
消费者在目标端读取契约，不把管理员秘密复制到库存或控制端输出。
契约字段以各组件 `install.yaml` 的渲染参数为准。

当前契约连接同机回环地址；Langfuse 依赖四个服务与应用部署在同一台机器。
应用自行创建数据库、用户和存储资源；Caddy 只加载 `sites.d/*.caddy`，
站点片段由应用组件管理。对应维护细节按 [索引](../index.md) 查阅。
