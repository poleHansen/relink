# Relink

基于 Hermes 的个人认知基础设施。

Relink 通过 Cognitive Kernel、Packs 和 Integration Adapters，为个人想法、计划、健康、论文以及未来领域提供可扩展的记忆、分析和主动行动能力。

项目架构与开发边界见 [docs/architecture.md](docs/architecture.md)。

## 使用方式

Relink 当前作为本地 MCP Server 被 Hermes 调用，不提供独立聊天 Web UI。

当前版本是本地 MVP：已支持显式保存、关键词与可选语义检索、对象关联、Goal 关联任务，以及通过独立 Pack 加载的想法和健康工作流。Idea Pack 与 Health Pack 均位于 `relink-plugins` 官方插件仓库，并按启用状态加载。论文工作流、主动提醒、自动上下文注入和生产部署还没有实现。

使用前需要准备：

- WSL/Linux 环境
- Python 3.11+
- Docker
- uv
- Hermes

## 本地启动

默认在 WSL 中执行项目命令。Windows PowerShell 只作为外层终端时，可以用 `wsl.exe bash -lc "..."` 调用。

克隆项目：

```bash
git clone <repo-url>
cd relink
```

创建本地环境配置：

```bash
cp .env.example .env
```

编辑 `.env`，至少确认数据库密码和连接串一致：

```env
POSTGRES_DB=relink
POSTGRES_USER=relink
POSTGRES_PASSWORD=change-me

DATABASE_URL=postgresql+psycopg://relink:change-me@127.0.0.1:5432/relink
EMBEDDING_BASE_URL=
EMBEDDING_API_KEY=
EMBEDDING_MODEL=
RELINK_ENV=development
RELINK_TIMEZONE=Asia/Shanghai
```

`EMBEDDING_BASE_URL`、`EMBEDDING_API_KEY` 和 `EMBEDDING_MODEL` 必须同时配置，Relink 才会调用 OpenAI-compatible `/embeddings` 接口并启用语义检索。三项都留空时，系统保持可用并只执行 PostgreSQL 全文关键词检索。不要把 Key 提交到仓库。

启动 PostgreSQL：

```bash
docker compose up -d
```

安装依赖：

```bash
uv sync --extra dev
```

初始化数据库：

```bash
uv run alembic upgrade head
uv run relink db check
```

配置 embedding 后，为已有对象补充向量：

```bash
uv run relink embeddings backfill
```

验证项目：

```bash
uv run pytest -q
```

如果从 Windows PowerShell 执行，使用：

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && uv run pytest -q"
```

## 接入 Hermes

Relink 使用 stdio 方式作为本地 MCP Server 运行。注册时需要把 Hermes 指向当前虚拟环境里的 `relink-mcp` 入口。

WSL/Linux 环境使用：

```text
<project-path>/.venv/bin/relink-mcp
```

示例：

```bash
hermes mcp add relink-cognitive \
  --command /mnt/d/code/relink/.venv/bin/relink-mcp \
  --env DATABASE_URL=postgresql+psycopg://relink:change-me@127.0.0.1:5432/relink \
  --env EMBEDDING_BASE_URL="$EMBEDDING_BASE_URL" \
  --env EMBEDDING_API_KEY="$EMBEDDING_API_KEY" \
  --env EMBEDDING_MODEL="$EMBEDDING_MODEL" \
  --env RELINK_TIMEZONE=Asia/Shanghai \
  --connect-timeout 20
```

验证注册结果：

```bash
hermes mcp list
hermes mcp test relink-cognitive
```

通过验证后，Hermes 就可以调用 Relink 的认知保存、搜索和任务工具。安装并启用对应 Pack 后，才会出现想法和健康领域工具。

安装并启用 Health Pack 后，健康任务流程由 Hermes 显式串联：先调用 `health_check` 获取 `next_actions`，再调用
`task_create` 创建关联健康目标的任务，最后使用 `task_update` 更新状态或使用
`task_list` 查询任务。`health_check` 不会自动创建任务，因此重复检查不会隐式产生重复任务。

未使用 embedding 时，移除上面三项 `EMBEDDING_*` 环境变量即可。

注意：Hermes MCP Inspector 和真实聊天端到端流程需要在本机 Hermes 环境中单独验证，不能只用单元测试代替。

## 当前工具

Core 默认工具：

- `service_health_check`
- `current_time`
- `cognitive_capture`
- `cognitive_search`
- `cognitive_related`
- `cognitive_get`
- `task_create`
- `task_list`
- `task_update`

安装并启用 `relink-pack-ideas` 后新增：

- `idea_capture`
- `idea_feasibility`
- `idea_related`

安装并启用 `relink-pack-health` 后新增：

- `goal_create`
- `goal_update`
- `health_log`
- `health_check`
