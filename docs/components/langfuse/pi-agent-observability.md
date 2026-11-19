# Pi Agent Trace 上报

Pi Agent 可通过扩展将会话、模型调用和工具调用写入 Langfuse 项目。Langfuse 服务部署、
入口和项目 API 密钥的获取方式见 [Langfuse](langfuse.md)。

## 使用前复核

每次安装、升级或排障前，先搜索并核对 Langfuse 官方 Pi Agent 集成文档、Pi 官方扩展文档
及目标 npm 包的当前 README、版本和依赖。两种扩展都可能改变事件模型、配置文件或兼容边界；
本卡只记录当前可复用的选择原则，不能代替上游文档。

- [Langfuse 官方 Pi Agent 集成](https://langfuse.com/integrations/developer-tools/pi-agent)
- [Pi 官方文档](https://pi.dev/docs)

## 扩展选择

| 维度 | 官方 `@langfuse/pi-observability-plugin` | 社区 `pi-langfuse` |
| --- | --- | --- |
| 维护方 | Langfuse；上游标记为实验性 | 社区维护；先审阅其仓库、README 和依赖 |
| 安装 | `pi install npm:@langfuse/pi-observability-plugin` | `pi install npm:pi-langfuse` |
| 配置位置 | `~/.pi/agent/langfuse.json` | `~/.pi/agent/pi-langfuse/config.json` |
| 常规采集 | turn、generation、tool、图像和 subagent | turn、generation、tool、会话状态、压缩和 lineage |
| system prompt | 当前实现仅消费 Pi 生命周期事件中的用户输入和工具结果；不要假设会采集最终 system prompt | `full-debug` 或 `LANGFUSE_CAPTURE_SYSTEM_PROMPT=true` 可记录最终 system prompt |
| 适用场景 | 优先使用官方维护的基础观测 | 需要查看最终 system prompt、细粒度隐私开关或更完整调试上下文 |

同一 Pi 作用域只能启用一个 Langfuse 扩展，否则会产生重复 trace 和相互干扰的
OpenTelemetry runtime。切换前确认 `pi list`，完成验证后移除旧扩展：

```bash
pi remove npm:@langfuse/pi-observability-plugin
pi remove npm:pi-langfuse
```

## 凭据与端点

使用 Langfuse 项目级 API key，而不是浏览器管理员密码。凭据来自运行节点受限的
`secrets.env`，只在受控环境按需读取；不得写入项目、shell 历史、工单或聊天。

配置文件必须为当前用户私有：目录 `0700`、文件 `0600`。自建服务的 host 必须包含部署的
子路径，例如 `https://<domain>/langfuse`；不能使用 Web 容器的回环端口。

官方扩展配置示例：

```json
{
  "publicKey": "pk-lf-...",
  "secretKey": "sk-lf-...",
  "baseUrl": "https://<domain>/langfuse",
  "userId": "operator-id",
  "environment": "local-debug"
}
```

社区扩展配置示例：

```json
{
  "publicKey": "pk-lf-...",
  "secretKey": "sk-lf-...",
  "host": "https://<domain>/langfuse",
  "userId": "operator-id",
  "privacyPreset": "full-debug",
  "capture": {
    "LANGFUSE_CAPTURE_SYSTEM_PROMPT": "true",
    "LANGFUSE_CAPTURE_TOOL_IO": "true"
  }
}
```

完整调试会上传提示、输出、工具 I/O 和 system prompt。扩展仍应脱敏常见密钥，但这不是将
敏感数据上传到共享 Langfuse 项目的许可；对不应留存的会话先禁用扩展或使用受限项目。

## 社区扩展的运行时依赖

社区扩展动态加载 Langfuse 与 OpenTelemetry 包。若 Pi 启动日志出现
`Cannot find module '@opentelemetry/...'` 或 `LangfuseSpanProcessor is not a constructor`，
不要将“Pi 正常回复”视为 trace 已上报。

先检查根级依赖解析，再根据目标包当前 `package.json` 补齐其声明的 peer dependencies，
并重跑 trace 验证。不要固定复制某次依赖版本；npm 的提升布局与 Pi 的扩展加载器会随版本变化。

```bash
cd ~/.pi/agent/npm
node --input-type=module -e 'await import("@langfuse/otel"); console.log("ok")'
```

## 验证与排障

1. 用 `pi list` 确认只安装了目标扩展。
2. 在受控项目运行带唯一标记的 Pi 请求，至少产生一次模型调用和一次工具调用。
3. 在 Langfuse 按 `userId`、环境或唯一标记定位新 trace，确认 generation、tool 与 token 数据。
4. 使用社区扩展时，选择 `Agent` observation，在 Attributes 的 metadata 中检查 `systemPrompt`；
   它不一定显示在根 span 的 Input 区域。
5. 认证或上报失败时先确认 HTTPS health、项目 API key、子路径 host 和扩展运行日志；
   不要读取或打印密钥。

官方扩展可使用 `LANGFUSE_TRACING_ENABLED=false pi` 临时禁用。移除扩展不会删除其配置文件；
需要撤销本机密钥副本时，应在确认没有回滚需求后单独删除对应的受限配置文件。
