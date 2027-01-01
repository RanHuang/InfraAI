# MariaDB

提供独立的关系数据库服务，应用自行创建数据库和角色。
[参数与原生物料](../../../modules/mariadb/vars.yaml) ·
[部署入口](../../../modules/mariadb/deploy.yaml) ·
[后检](../../../modules/mariadb/post_check.yaml)

## 维护要点

- 使用官方 Linux x86_64 原生归档和 systemd，不依赖 Docker 或 Registry。目标须满足官方
  systemd bintar 的 glibc 要求；CentOS 7 不在支持范围。
- 官方 10.11 系列没有 aarch64 bintar，本模块 pre_check 也只接受 x86_64；aarch64 或只有
  普通账号（无 sudo）的节点不走本模块，改用手动前缀解包 + `systemd --user`，见
  [aarch64 手动部署](../../guides/mariadb-aarch64-manual-deployment.md)。
- 预检验证归档摘要和路径安全，安装后、数据初始化前检查动态库及程序版本。缺失依赖须
  使用目标发行版的软件包解决，不能替换系统 glibc 或链接不同 SONAME 的库绕过。
- 初始化仅在空数据目录执行，先通过私有 Unix socket 引导并禁止网络，再设置 root 密码、
  删除临时高权限账号，最后通过 `bind-address=0.0.0.0` 监听所有 IPv4 网卡。组件配置通过
  `--defaults-file` 显式加载，不读取主机历史 MariaDB/MySQL 配置。root 仍仅限 localhost；
  远程应用须自行创建最小权限账号并限制来源，同时配置主机防火墙和云安全组。
- `connection.env` 供同机消费者读取管理员连接；部署账号可执行
  `cat /opt/infra/mariadb-config/connection.env` 获取 root 用户名和密码，不得将输出写入日志。
  其中 `MARIADB_HOST=127.0.0.1` 仅用于同机管理，`0.0.0.0` 不能作为应用连接目标。
  客户端配置和数据、凭据分开保存；数据版本标记与组件版本一致，重入不得自动接管外部数据
  或切换数据库版本。
- 版本目录由 root 持有，数据目录由部署账号持有。配置或单元变化才重启服务；同配置重入
  保留数据、密钥和初始化状态。
- 后检包含 systemd 启用状态、认证 TCP 连接、监听地址、实际版本和查询。原生二进制、初始化
  及数据恢复仍须在实际目标系统验收，不能仅依赖本地发布检查。
- [卸载](../../../modules/mariadb/uninstall.yaml) 默认不执行，启用后只移除服务单元和
  稳定软链接，保留版本目录、数据、配置及凭据，不等同于回滚或清空数据库。
