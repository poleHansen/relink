# Hermes MCP 集成

## 本地开发

Relink 当前通过 stdio 作为本地 MCP Server 运行。Hermes 直接启动项目虚拟环境中的入口：

```text
/mnt/d/code/relink/.venv/bin/relink-mcp
```

手动注册：

```bash
hermes mcp add relink-cognitive \
  --command /mnt/d/code/relink/.venv/bin/relink-mcp \
  --env DATABASE_URL=postgresql+psycopg://relink:<password>@127.0.0.1:5432/relink \
  --env EMBEDDING_BASE_URL="$EMBEDDING_BASE_URL" \
  --env EMBEDDING_API_KEY="$EMBEDDING_API_KEY" \
  --env EMBEDDING_MODEL="$EMBEDDING_MODEL" \
  --env RELINK_TIMEZONE=Asia/Shanghai \
  --connect-timeout 20
```

注册后验证：

```bash
hermes mcp list
hermes mcp test relink-cognitive
```

Core 默认启用：

```text
service_health_check
current_time
cognitive_capture
cognitive_search
cognitive_related
cognitive_get
task_create
task_list
task_update
pack_list
pack_install
```

### Pack Catalog 与 Hermes Skills 的区别

Relink 的 `pack_list` 只查询官方 `relink-plugins/catalog.toml` 中的 Pack，
返回每个 Pack 当前是否已安装和启用。Relink 的 `pack_install` 按 `pack_id`
安装官方 Pack。

这两个工具与 Hermes 自己的 Skill Catalog 无关。用户要求查询或安装 Relink
Pack 时，应调用 `pack_list` 或 `pack_install`，不要调用 Hermes 的
`skills_list` 等 Skill 工具。

安装并启用 `relink-pack-ideas` 后新增：

```text
idea_capture
idea_feasibility
idea_related
```

安装并启用 `relink-pack-health` 后新增：

```text
goal_create
goal_update
health_log
health_check
```

## 运行验证

先确认 MCP Server 能连接 PostgreSQL，再启动新的 Hermes 会话执行：

```text
记住：我想研究个人认知助手
搜索我之前记录的相关想法
读取刚才记录的完整内容
分析这个想法的可行性，并先搜索外部资料
```

预期行为：

```text
Hermes 调用 cognitive_capture 保存原文和来源；
Hermes 调用 cognitive_search / cognitive_get 返回对象及来源。
安装并启用 Idea Pack 后，Hermes 先使用自己的 web_search 获取资料，再调用 idea_feasibility
保存分析、证据来源和下一步行动。
安装并启用 Health Pack 后，Hermes 可调用 goal_create 创建减脂等健康目标，调用 health_log
保存当天饮食或运动记录，再调用 health_check 进行当天营养估算。
Hermes 可将 health_check 返回的 next_actions 显式传给 task_create，创建关联健康目标的任务，
再通过 task_update 更新任务状态或通过 task_list 查询任务。health_check 不会自动创建任务。
当用户需要精确到时分秒的当前时间时，Hermes 调用 current_time。
```

`idea_feasibility` 不会递归调用 Hermes。外部搜索由 Hermes 完成，搜索结果作为
`evidence` 参数传入 Relink 后持久化。

只有 `EMBEDDING_BASE_URL`、`EMBEDDING_API_KEY` 和 `EMBEDDING_MODEL` 同时存在时，
Relink 才会向 OpenAI-compatible embedding endpoint 发送请求。三项都不配置时，
`cognitive_search` 继续执行关键词检索；不要在仓库或聊天记录中保存 API Key。

## 时间上下文

Hermes 的 System Prompt 负责注入当前日期，例如 `当前日期：2026-08-27`。
Relink 只提供按需查询精确时间的 `current_time` 工具，避免把秒级变化的时间放进
每轮提示词。`current_time` 使用 `RELINK_TIMEZONE`，未配置时默认为
`Asia/Shanghai`。

## 重要边界

- MCP Server 使用项目自己的 `.venv`，不要依赖系统 PATH。
- MCP 工具的标准输出只能用于 MCP 协议，调试日志必须写入标准错误。
- Hermes 配置位于 `~/.hermes/config.yaml`，不提交到项目仓库。
- 本地开发不需要 HTTP MCP 服务。
- 远程部署时再切换到 Streamable HTTP，并增加认证和网络隔离。

## 重新注册

移除旧配置：

```bash
hermes mcp remove relink-cognitive
```

重新注册：

```bash
hermes mcp add relink-cognitive \
  --command /mnt/d/code/relink/.venv/bin/relink-mcp \
  --env DATABASE_URL=postgresql+psycopg://relink:<password>@127.0.0.1:5432/relink \
  --env EMBEDDING_BASE_URL="$EMBEDDING_BASE_URL" \
  --env EMBEDDING_API_KEY="$EMBEDDING_API_KEY" \
  --env EMBEDDING_MODEL="$EMBEDDING_MODEL" \
  --env RELINK_TIMEZONE=Asia/Shanghai \
  --connect-timeout 20
```
