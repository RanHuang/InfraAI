# PostgreSQL

提供独立的关系数据库服务，应用自行创建数据库和角色。
[参数与镜像](../../../modules/postgresql/vars.yaml) ·
[部署入口](../../../modules/postgresql/deploy.yaml) ·
[后检](../../../modules/postgresql/post_check.yaml)

## 维护要点

- 依赖 Docker；`connection.env` 供同机消费者读取管理员连接，凭据由本组件持有。
- 数据目录只在首次部署时设置为镜像的 postgres UID/GID。重入不能改成 root 归属，
  否则运行中的服务会失去数据访问权限；更换镜像时核对其 UID/GID。
- 旧安装重入时先迁移控制目录中的密钥、环境和连接文件归属，保留其内容和权限；
  该迁移不包含数据库数据目录。
- [预检](../../../modules/postgresql/pre_check.yaml) 根据 `PG_VERSION` 拒绝主版本不匹配的数据。
  主版本升级需另行迁移，不能靠更换镜像标签完成。
- 镜像由本机 Registry 发布并以 digest 启动；启动脚本会先确认本地 digest 引用存在，
  正常重启不依赖仓库可用。
- 后检包含连接就绪和认证查询；应用初始化失败时先确认数据库服务和契约可用。
- [卸载](../../../modules/postgresql/uninstall.yaml) 默认不执行，启用后只移除服务和容器，
  保留数据、配置及凭据，不等同于回滚或清空数据库。
