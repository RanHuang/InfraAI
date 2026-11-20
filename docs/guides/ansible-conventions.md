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

## 运行账号与权限

部署账号取库存中的 `ansible_user`。安装任务按需提权：系统目录、服务管理、
用户组和既有文件的归属迁移使用 `become`；部署目录中的控制文件由部署账号持有。
旧控制文件和镜像缓存（含发布锁）须在普通账号验证、渲染或发布前完成归属迁移。
递归迁移只改属主和属组，保留文件内容及权限，不跟随子项符号链接；
不得对部署根目录或其他服务的持久数据整体递归改属主。

Redis、Registry 原生进程以及 PostgreSQL、Caddy、Langfuse 的 systemd Docker
客户端使用部署账号。Docker daemon 仍以 root 运行，容器内用户由镜像决定；
PostgreSQL、Caddy 的持久目录与 ClickHouse、MinIO 的专用账号目录须保留各自归属。
部署账号需要加入 `docker` 组，该权限等同 root，不能视为安全隔离。

## 组件间契约

PostgreSQL、Redis、ClickHouse、MinIO 各自管理服务、管理员凭据和 `connection.env`。
消费者在目标端读取契约，不把管理员秘密复制到库存或控制端输出。
契约字段以各组件 `install.yaml` 的渲染参数为准。

当前契约连接同机回环地址；Langfuse 依赖四个服务与应用部署在同一台机器。
应用自行创建数据库、用户和存储资源；Caddy 只加载 `sites.d/*.caddy`，
站点片段由应用组件管理。对应维护细节按 [索引](../index.md) 查阅。
