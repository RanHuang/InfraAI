# MySQL

在 Linux x86_64 或 aarch64 单节点通过 Ansible 部署 MySQL 8 原生服务，应用自行创建数据库和角色。
[参数与物料](../../../modules/mysql/vars.yaml) ·
[部署入口](../../../modules/mysql/deploy.yaml) ·
[后检](../../../modules/mysql/post_check.yaml) ·
[libaio 离线安装](../../../modules/mysql/install_libaio_offline.sh)

## 维护要点

- 按目标机 `ansible_architecture` 选择 x86_64 或 aarch64 归档和校验和，两种物料均要求 glibc 2.28 或更新版本；
  aarch64 尚未实机验证。归档解包到部署根的版本目录，稳定软链指向版本目录，不安装进系统 RPM 库。
- `deploy.yaml` 依次执行 download、pre_check、install、post_check，生成系统级 `mysqld.service`，
  数据库进程以部署账号运行。当前未加入 `modules.list`，组件重入直接执行其 playbook。
- 归档运行依赖 libaio、libnuma、libstdc++ 等动态库。缺少 `libaio.so.1` 时，先用系统包管理器
  从软件仓库安装；仍有缺失且存在 `libaio.so.1t64` 时创建兼容软链；无法解决时，Debian 系目标
  通过独立脚本校验并安装离线库包。脚本的 RPM 分支供后续物料扩充，不替换系统 glibc。
- 与 MariaDB 同机并存时端口错开（默认 3406），`mysqlx=0` 关闭 X Plugin（不监听 33060）。
  root 仍仅限 localhost，远程应用须另建最小权限账号并限制来源。
- 初始化只在空数据目录执行：`--initialize-insecure` 生成空密码 `root@localhost`，引导阶段
  `skip-networking` 并经 socket 连接设置 root 密码，随后切换为配置的监听地址。
  `data-version` 与 `initialized` 标记阻止接管未托管数据和版本切换。
- secrets 用 `database` profile，与 MariaDB 共用 `DATABASE_ROOT_USER`/`DATABASE_ROOT_PASSWORD`。
  `connection.env` 只供同机消费者读取管理员连接（0600，不得写入日志），
  `MYSQL_HOST=127.0.0.1` 不能作为应用连接目标。
- 同配置重入保留数据、密钥与初始化状态，只有配置或 unit 变化才重启；卸载默认拒绝，启用后
  只移除系统 unit 和稳定软链，保留版本目录、数据与配置。
