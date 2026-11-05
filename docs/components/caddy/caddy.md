# Component Knowledge Card: `caddy`

## Purpose

Provides a reusable single-node Caddy HTTP/HTTPS entrypoint. Components publish
site snippets into `sites.d`; Caddy loads all of them, so it is not tied to
Langfuse.

## Ownership and Scope

- Module directory: `modules/caddy/`
- Supported OS/architecture: Linux `x86_64`
- Dependencies: `base` and `docker`; one or more `caddy` nodes
- Shared entrypoint settings: `caddy_http_port`, `caddy_https_port`, and
  `caddy_tls_enabled` in the `all` inventory group. `configure.py -c langfuse`
  keeps them aligned with the Langfuse configuration.

## Version and Sources

- Version: Caddy 2.10.2
- Artifact: `caddy-image-x86_64-2.10.2.tar.gz`
- SHA-256: `fa564cf4a4e84c3198ed6abfb2fbabd099ee53330a161d291029d90da6ea4ddd`
- Source: official `caddy:2.10.2` image, built and uploaded on the `aliyun`
  build host
- Integrity: download checksum plus target-side archive check

## Offline Artifacts

The `docker save | gzip` archive is placed in `download_dir` and loaded with
`docker load --input`.

## Deployment Flow

1. `download.yaml` fetches the image archive.
2. `pre_check.yaml` validates the archive, platform, and entrypoint ports.
3. `install.yaml` creates `{{ base_deploy_dir }}/caddy`, `sites.d`, and the
   data/config directories; loads the image; renders the global Caddyfile and
   `caddy.service`; validates the configuration with the offline image; and
   starts Caddy.
4. `post_check.yaml` verifies the unit, running configuration validation, and
   the binary version.

Caddyfile semantics:

```text
{
    admin off
    http_port <caddy_http_port>
    https_port <caddy_https_port>
    # auto_https off only when caddy_tls_enabled is false
}
import /etc/caddy/sites.d/*.caddy
```

Components write `0644` snippet files into `sites.d`. Langfuse writes a
`/langfuse*` site that proxies to its Web port. TLS mode relies on public DNS
and ACME reachability and never falls back to HTTP.

## Validation and Operations

- Pre-check: image archive, platform, ports.
- Post-check: active unit, `caddy validate`, `caddy version`.
- Upgrade: load the new image and restart the unit; keep the data/config
  directories for ACME state.
- Uninstall: disabled by default; removes the unit/container and keeps
  `sites.d`, data, configuration, and ACME state.
- Common failures: `port_conflict`, `caddy_version_mismatch`, TLS/ACME errors
  surfaced by the component that owns the site.

## Change Record

| Date | Change | Validation |
| --- | --- | --- |
| 2026-11-05 | New generic entrypoint; artifact built on `aliyun` | Python regression suite; single-node x86_64 HTTP deployment passed with `changed=0` on redeploy |
