# AGENTS.md

InfraAI 部署 Linux 单节点 CPU AI Agent 基础设施。

## 按需阅读

- 启动时只需读取本文件；需要部署入口时读 [README.md](README.md)。
- 按任务从 [docs/index.md](docs/index.md) 选择指南或组件知识卡，不批量读取文档库。
- 以代码为事实来源；文档只记录必要操作、约束和维护经验，不复制版本、校验和、变量表或执行清单。

## 改动边界

- 未经用户明确授权，不改变 `modules.list`、`install.sh`、`download.sh` 的组件选择、顺序及状态行为。
- 未经明确批准的架构变更，不引入 GPU、CUDA、NVIDIA 或本地模型运行时依赖。
- 组件变更只更新受影响的知识卡；新增卡按索引中的模板取舍内容。删除失效和重复内容，不保留环境地址、凭据或临时验收记录。
- `docs/`、本文件、`tests/` 和缓存不进入发布包；不提交生成的归档、库存备份、运行时密钥或状态。

## 验证

- 提交前运行 `python3 -m pytest tests -v`。
- 部署行为、包内容或发布工具变更，还须运行 `bash tools/verify_release.sh`。
- 实机安装、HTTP/HTTPS 和 trace 验收须实际执行后才能声称通过。
