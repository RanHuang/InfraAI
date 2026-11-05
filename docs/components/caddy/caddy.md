# Caddy

提供独立的 HTTP/HTTPS 入口，应用通过站点片段接入。
[参数与镜像](../../../modules/caddy/vars.yaml) ·
[部署入口](../../../modules/caddy/deploy.yaml) ·
[后检](../../../modules/caddy/post_check.yaml)

## 维护要点

- 依赖 Docker；全局 Caddyfile 加载 `sites.d/*.caddy`，片段内容和生命周期由应用管理。
  修改站点片段后需验证配置并使运行中的 Caddy 加载变更。
- 全局 HTTP/HTTPS 端口及 TLS 开关须与应用入口一致。
  Langfuse 配置生成会同步共享库存值，配置完成后再部署 Caddy 和应用。
- ACME 需要域名解析和验证流量可达；数据/config 目录保存证书状态，重部署不能清空。
- 镜像由本机 Registry 发布并以 digest 启动；Caddyfile 验证和运行必须使用同一镜像身份。
- 后检验证 unit、配置及版本；具体应用 HTTP/HTTPS 可用性由应用后检负责。
- [卸载](../../../modules/caddy/uninstall.yaml) 默认不执行，启用后移除服务和容器，
  保留站点片段、配置和 ACME 状态。
