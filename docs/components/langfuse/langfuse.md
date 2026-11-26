# Langfuse

提供 Web/Worker 观测应用，依赖独立的 PostgreSQL、Redis、ClickHouse、MinIO 和 Caddy。
[参数与镜像](../../../modules/langfuse/vars.yaml) ·
[部署入口](../../../modules/langfuse/deploy.yaml) ·
[后检](../../../modules/langfuse/post_check.yaml)

## 部署限制

- 只允许一个 Linux `x86_64` 节点。依赖契约使用回环地址，所有服务必须与应用同机部署。
  先部署依赖组件；Langfuse 在目标端读取四份 `connection.env`，不管理依赖服务。
- 浏览器/API 入口固定为 `/langfuse`。Web 镜像须在构建时设置
  `NEXT_PUBLIC_BASE_PATH=/langfuse`，运行时设置环境变量不能替代这一步。
- Langfuse 只消费依赖端口；调整依赖服务使用各自组件变量。
  入口端口/TLS 改动需同步 Caddy 全局配置及站点片段。
- 当前启用 v4 observation API 的预览迁移开关，trace 后检依赖该 API；
  更换版本时核对上游支持和数据迁移，不能将镜像降级视为数据回滚。
- Web 和 Worker 镜像必须一同发布到本机 Registry，并以各自 digest 启动；
  任一镜像准备失败时不应切换应用。

## 外部入口与排障

浏览器流量可经独立的公网入口代理进入运行节点；该代理不是 Langfuse 组件的一部分。
通用链路为：

```text
browser -> DNS / domain routing -> public ingress proxy
        -> private runtime node:80 -> Caddy -> 127.0.0.1:3000 (Langfuse Web)
```

- 入口代理将 `/langfuse` 及其子路径转发到运行节点的 Caddy，`proxy_pass` 不带
  URI 后缀以保留完整路径；不要向浏览器暴露 Web 的 `3000` 端口。
- 入口代理须传递原始 `Host`。Caddy 站点片段的站点地址与
  `NEXTAUTH_URL` 必须同时使用浏览器实际访问的域名和协议；二者由
  `langfuse.domain`、端口和 TLS 设置共同生成。
- 当公网入口代理终止 TLS、运行节点仍以 HTTP 回源时，保持
  `langfuse.tls_enabled: false`，设置 `langfuse.external_tls_terminated: true`。
  该设置只将 `NEXTAUTH_URL` 和 Langfuse 后检使用的公开 URL 设为 HTTPS；
  它不会让 Caddy 申请证书或改变内网回源协议。
- Caddy 只反向代理到同机回环 Web 端口。数据库、Redis、ClickHouse 和 MinIO
  不应成为公网入口。

若入口返回 `200` 但响应体为空，先不要将其视为 Langfuse Web 健康。典型原因是入口代理
传递了公网 `Host`，而 Caddy 站点仍只匹配旧的私网地址；请求未命中 `handle /langfuse*`，
因此没有进入 Web。此时在运行节点分别以旧 Host 和浏览器使用的 Host 请求
`http://127.0.0.1/langfuse`，可直接区分 Caddy Host 匹配问题和 Web 问题。

建议按由外到内的顺序采集证据：

1. 请求 `http[s]://<domain>/langfuse/api/public/health`，确认状态和 JSON 正文；
   仅有 `200` 不足以证明请求已到达应用。
2. 请求 `/langfuse`，确认返回 HTML 且页面的 `/langfuse/_next/...` 静态资源可访问。
3. 在运行节点检查 Caddy 站点片段和 `web.env` 的 `NEXTAUTH_URL`、
   `NEXT_PUBLIC_BASE_PATH`，不得读取或输出 `secrets.env`。
4. 对比 `Host: <public-domain>` 和站点配置的 Host 的响应。若不同，先修正部署配置中的
   `langfuse.domain`，再重入 Langfuse playbook；不要手工长期修改生成的 Caddy 片段。
5. 重入后复查 Caddy、Web、Worker 的 systemd 状态，并执行组件 HTTP 与 trace 后检。

## 从 HTTP 切换为 HTTPS

1. 修改部署配置：`langfuse.domain` 使用浏览器实际访问的域名，`langfuse.tls_enabled: true`，
   `langfuse.https_port` 保持 `443`。配置生成会把端口和 TLS 开关同步到 Caddy 共享值。
2. 依次重入 Caddy 和 Langfuse。TLS 开启时 Caddyfile 不再写入 `auto_https off`，
   Caddy 按域名自动申请证书并添加 HTTP 到 HTTPS 跳转；Langfuse 的站点片段和
   `NEXTAUTH_URL` 也随之生成 HTTPS 地址。
3. 切换前确认域名已解析到运行节点，节点安全组和主机防火墙放行 80/443；
   ACME 与证书状态要求见 [Caddy](../caddy/caddy.md)。证书签发失败时 Caddy 不会静默回退 HTTP。
4. 验证 HTTPS 入口：`/langfuse/api/public/health` 返回 JSON、页面和 `/langfuse/_next/...`
   静态资源可访问、HTTP 请求返回跳转；证书问题查看 Caddy 的 ACME 日志，
   之后重新执行 Langfuse 的 HTTP 与 trace 后检。

切换后浏览器统一使用域名访问。不要混用 IP 和域名登录，登录回调会跳到 `NEXTAUTH_URL`
指定的地址；也不要手工长期修改生成的站点片段。

## 访问与鉴权

浏览器访问 `<public-url>/langfuse` 使用 Langfuse 自身的初始管理员账户，不依赖入口代理的
Basic Auth。首次部署生成的登录账户和项目 API 密钥保存在运行节点的
`<langfuse-home>/secrets.env`，归部署账号所有，文件权限为 `0600`。

在受控终端上仅按需读取以下变量：

```bash
grep -E '^(LANGFUSE_INIT_USER_EMAIL|LANGFUSE_INIT_USER_PASSWORD)=' \
  <langfuse-home>/secrets.env
```

- `LANGFUSE_INIT_USER_EMAIL` 与 `LANGFUSE_INIT_USER_PASSWORD` 用于浏览器登录。
- `LANGFUSE_INIT_PROJECT_PUBLIC_KEY` 与 `LANGFUSE_INIT_PROJECT_SECRET_KEY` 用于项目 SDK、
  OTLP 或 Public API 的项目级鉴权，不是浏览器密码。
- 不要将上述命令输出写入聊天、工单、终端日志、脚本参数或仓库。不得删除 `secrets.env`
  以尝试重置账号或密钥；密钥由首次部署生成，后续重入会复用。

## 初始化与恢复

应用持有自己的数据库/ClickHouse 用户、MinIO 用户和 bucket，
初始化及所需授权见 [runtime.py](../../../modules/langfuse/files/runtime.py)。
管理员凭据仍属于依赖组件；应用密钥首次在目标端生成并复用，不能通过删除 `secrets.env` 重试。

依赖缺失或不健康时先修复对应组件，再重新执行 Langfuse playbook。
初始化标记存在时仍会验证资源，标记不是跳过健康检查的依据。
后检通过 Caddy 写入并读取根/子 span；状态复用及新写入验收见 [测试指南](../../guides/test-environment.md)。

[卸载](../../../modules/langfuse/uninstall.yaml) 默认不执行，启用后移除 Web/Worker unit、
容器和站点片段，保留配置、密钥、缓存及依赖数据。升级前另行备份和验证 PostgreSQL、
ClickHouse、MinIO 数据；工程没有自动备份、迁移回滚或恢复流程。
