# MySQL

在无 root 的 linux aarch64 节点以脚本生命周期部署单节点 MySQL 8 原生服务，应用自行创建数据库和角色。
[参数与物料](../../../modules/mysql/vars.yaml) ·
[部署入口](../../../modules/mysql/deploy.sh) ·
[后检](../../../modules/mysql/post_check.sh)

## 维护要点

- 官方没有该系列的 aarch64 systemd bintar，本模块使用官方 linux-glibc2.28 aarch64 归档，
  解包到部署根的版本目录，稳定软链指向版本目录；不安装进系统 RPM 库。当前只接受 aarch64，
  x86_64 节点待扩充。
- 不进入 `modules.list` 与主安装流程（主流程依赖 Ansible 和 root）。`deploy.sh` 依次执行
  download、pre_check、install、post_check；部署账号需要 `systemd --user` 且开启 linger，
  拿到的是 user unit `mysqld.service`。
- 归档运行依赖 libaio、libnuma 与 libstdc++，随包自带 OpenSSL 3 等私有库。初始化前后检查
  动态库与程序版本；缺失依赖用发行版软件包解决，不替换系统 glibc。
- 与 MariaDB 同机并存时端口错开（默认 3406），`mysqlx=0` 关闭 X Plugin（不监听 33060）。
  root 仍仅限 localhost，远程应用须另建最小权限账号并限制来源。
- 初始化只在空数据目录执行：`--initialize-insecure` 生成空密码 `root@localhost`，引导阶段
  `skip-networking` 并经 socket 连接设置 root 密码，随后切换为监听所有 IPv4 网卡。
  `data-version` 与 `initialized` 标记阻止接管未托管数据和版本切换。
- secrets 用 `database` profile，与 MariaDB 共用 `DATABASE_ROOT_USER`/`DATABASE_ROOT_PASSWORD`。
  `connection.env` 只供同机消费者读取管理员连接（0600，不得写入日志），
  `MYSQL_HOST=127.0.0.1` 不能作为应用连接目标。
- 同配置重入保留数据、密钥与初始化状态，只有配置或 unit 变化才重启；卸载默认拒绝，启用后
  只移除 user unit 和稳定软链，保留版本目录、数据与配置。
