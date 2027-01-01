# 在无 root 的 aarch64 节点手动部署 MariaDB

本页是 [MariaDB 知识卡](../components/mariadb/mariadb.md) 之外的手动路径：适用于
aarch64 且只有普通部署账号（无 sudo）的节点，不进入 `modules.list` / `install.sh`，
也不修改仓库的 x86_64 模块。版本、物料与变量以
[vars.yaml](../../modules/mariadb/vars.yaml) 为准。

## 适用条件与约束

- 官方 MariaDB 10.11 系列仅发布 x86_64 systemd bintar；aarch64 使用官方 el8 aarch64
  RPM（server / client / common / shared 与配套 galera-4），版本与 `mariadb_version`
  一致，摘要按官方 `sha256sums.txt` 校验。
- 部署账号可写部署根与数据根；两者可以是管理员预先建好的软链，最终目录必须归部署账号
  所有。需要可用的 `systemd --user`（能执行 `systemctl --user`）与 `python3`。
- 不把 RPM 安装进系统 RPM 库：避免替换系统 `mariadb-connector-c` 提供的客户端库、引入
  系统账号和额外依赖，也不需要 root。无 root 时版本目录归部署账号所有（与仓库模块
  “版本目录由 root 持有”不同）。

## 目录

```text
<base_deploy_dir>/mariadb-<version>-linux-systemd-aarch64/usr/...  # RPM 解包前缀
<base_deploy_dir>/mariadb -> 版本目录
<base_deploy_dir>/mariadb-config/  # 0700: secrets.env、client.cnf、connection.env、mariadb.cnf、data-version、initialized
<base_deploy_dir>/tmp/mariadb/     # 0700: socket、pid
<data_root>/mariadb/               # 0700: 数据目录
<data_root>/download/              # 官方 RPM 留存
```

RPM 前缀中 `mariadbd` 在 `usr/sbin`，`mariadb-install-db` 在 `usr/bin`，插件在
`usr/lib64/mysql/plugin`，数据字典文件在 `usr/share/mysql`。

## 步骤

1. 校验物料摘要，按 `rpm2cpio <rpm> | cpio -idmu` 解包到版本目录，建 `mariadb` 软链；
   核对 `<home>/usr/sbin/mariadbd --no-defaults --version` 与 `ldd` 无缺失。
2. 复制 [generate_secrets.py](../../utils/target/generate_secrets.py) 与
   [render_file.py](../../utils/target/render_file.py) 到配置目录；生成 `secrets.env`
   （`--profile database`），渲染 `mariadb-client.cnf`、`connection.env`，写 `data-version`。
3. 配置沿用 [mariadb.cnf.j2](../../modules/mariadb/template/mariadb.cnf.j2) 的项，路径按
   RPM 前缀调整：`basedir=<home>/usr`、`plugin_dir=<home>/usr/lib64/mysql/plugin`。
   引导阶段加 `skip-networking`，稳定配置去掉。
4. 初始化：`mariadb-install-db --defaults-file=<cnf> --basedir=<home>/usr
   --auth-root-authentication-method=socket --auth-root-socket-user=<deploy_user>
   --skip-test-db --user=<deploy_user>`；随后用 `<deploy_user>` 经 socket 执行
   bootstrap SQL（设置 `root@localhost` 密码、清理空用户与非 localhost root、DROP 该
   临时账号），写 `initialized` 并删除 bootstrap 文件。
5. user unit：`~/.config/systemd/user/mariadb.service`，`Type=simple`、
   `ExecStart=<home>/usr/sbin/mariadbd --defaults-file=<cnf>`、`LimitNOFILE=65535`、
   `Restart=on-failure`、`WantedBy=default.target`（用户单元不写 `User=/Group=`）。
   执行 `loginctl enable-linger <deploy_user>`；导出 `XDG_RUNTIME_DIR` 后使用
   `systemctl --user enable/start/restart mariadb.service`。
6. 后检按 [post_check.yaml](../../modules/mariadb/post_check.yaml) 的检查项做等价验证
   （is-active、is-enabled、TCP ping、版本与 `@@bind_address` 查询、监听），再加跨 SSH
   会话存活与外部 TCP 可达检查。

## 已知限制与经验

- `mariadb-install-db` 只给 `--defaults-file` 不会解析 basedir，必须显式
  `--basedir=<home>/usr`，否则报找不到 `my_print_defaults`。
- 10.11 的 `--auth-root-authentication-method=socket --auth-root-socket-user=<deploy_user>`
  初始化后，`root@localhost` 与 `<deploy_user>@localhost` 都记录为 `mysql_native_password`；
  引导 SQL 若用 `root` + 随机密码经 socket 连接会 `Access denied`（1698），必须用
  `<deploy_user>` 经 socket 连接，完成后再删除该账号。
- 无 sudo 时 `mariadb-install-db` 对 `auth_pam_tool` 的 chown 会失败（不中断初始化），
  PAM 认证插件不可用。
- `systemd --user` 需要 linger 才能在注销或重启后常驻，否则最后一个会话退出后 user
  manager 会停止；整机重启自启需实测。
- 端口/数据目录预检、未托管数据拒绝、`data-version` 与 `initialized` 防重入语义与仓库
  模块一致；root 仍仅限 localhost，远程应用需另建最小权限账号并限制来源。
- 卸载只停用并删除 user unit 与稳定软链，保留版本目录、数据与配置（与
  [uninstall.yaml](../../modules/mariadb/uninstall.yaml) 语义一致）。
- 本路径是手动流程，未接入 `modules.list`，仓库模块仍为 x86_64-only；实机验收要求见
  [测试指南](test-environment.md)。

## 相关

- [MariaDB 组件知识卡](../components/mariadb/mariadb.md)
- [文档索引](../index.md)
