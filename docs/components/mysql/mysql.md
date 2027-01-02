# MySQL

在 Linux x86_64 或 aarch64 单节点通过 Ansible 部署 MySQL 8 原生服务，应用自行创建数据库和角色。
[参数与物料](../../../modules/mysql/vars.yaml) ·
[部署入口](../../../modules/mysql/deploy.yaml) ·
[初始化与恢复](../../../modules/mysql/bootstrap.yaml) ·
[后检](../../../modules/mysql/post_check.yaml) ·
[libaio 离线安装](../../../modules/mysql/install_libaio_offline.sh)

## 维护要点

- 按目标机 `ansible_architecture` 选择 x86_64 或 aarch64 归档和校验和，两种物料均要求 glibc 2.28 或更新版本；
  aarch64 尚未实机验证。归档解包到部署根的版本目录，稳定软链指向版本目录，不安装进系统 RPM 库。
- 服务通过系统级 systemd unit 以部署账号运行。当前未加入 `modules.list`，
  物料就绪后用 `ansible-playbook modules/mysql/deploy.yaml --skip-tags download` 重入。
- 归档运行依赖 libaio、libnuma、libstdc++ 等动态库。缺少 `libaio.so.1` 时，先用系统包管理器
  从软件仓库安装；仍有缺失且存在 `libaio.so.1t64` 时创建兼容软链；无法解决时，Debian 系目标
  通过独立脚本校验并安装离线库包。脚本的 RPM 分支供后续物料扩充，不替换系统 glibc。
- 与 MariaDB 同机并存时端口错开（默认 3406），`mysqlx=0` 关闭 X Plugin。
  预检核对 unit、启动命令和监听进程，无法确认端口归属时停止。其他进程监听 33060 不影响本实例。
  root 仍仅限 localhost，远程应用须另建最小权限账号并限制来源。
- 初始化只在空数据目录执行：`--initialize-insecure` 生成空密码 `root@localhost`，引导阶段
  `skip-networking` 并经 socket 连接设置 root 密码，随后切换为配置的监听地址。
  `data-version` 与 `initialized` 标记阻止接管未托管数据和版本切换。改密后中断可直接重跑，
  引导任务先验证已有凭据。已有版本标记时若密钥缺失，须从备份恢复原 `secrets.env`，
  不要删除标记或重新生成密码。
- secrets 用 `database` profile，与 MariaDB 共用 `DATABASE_ROOT_USER`/`DATABASE_ROOT_PASSWORD`。
  `connection.env` 只供同机消费者读取管理员连接（0600，不得写入日志），
  `MYSQL_HOST=127.0.0.1` 不能作为应用连接目标。
- 同配置重入保留数据、密钥与初始化状态。慢查询日志默认关闭，启用后需管理数据目录下的日志容量。
  卸载默认拒绝，启用后只移除系统 unit 和稳定软链，保留版本目录、数据与配置。
