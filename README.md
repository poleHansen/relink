# Relink

Relink 是运行在 [Hermes](https://github.com/NousResearch/hermes-agent) 之上的个人认知后端。Hermes 负责聊天渠道、会话、模型运行和消息投递；Relink 负责保存可追溯的认知对象、检索、关联、目标与任务，以及按需加载的领域 Pack。

Relink 以本地 stdio MCP Server 的形式接入 Hermes，不提供独立聊天 Web UI。

项目架构和边界见 [docs/architecture.md](docs/architecture.md)。

## 功能

- 保存带原始来源的认知对象，并按关键词检索。
- 可选接入 OpenAI-compatible embedding API，启用语义检索和向量补全。
- 建立对象关联，保存分析、目标和关联任务。
- 通过 Python entry point 加载独立 Pack。
- 提供 Idea Pack 的想法记录、关联和可行性分析。
- 提供 Health Pack 的健康目标、饮食/运动记录和每日营养估算。

## 前置条件

- WSL/Linux 环境。
- Python 3.11+ 和 `uv`。
- Docker Compose，用于运行 PostgreSQL + pgvector。
- Git。
- Hermes，仅在需要通过聊天渠道调用 Relink 时需要。

下面的命令均在 WSL/Linux 中执行。若从 Windows PowerShell 调用，请使用：

```powershell
wsl.exe bash -lc "cd /path/to/relink && <command>"
```

## 快速开始

只克隆 Relink Core，并保存本地路径：

```bash
git clone https://github.com/poleHansen/relink.git

export RELINK_HOME="$(pwd)/relink"
cd "$RELINK_HOME"
```

创建本地配置并安装依赖：

```bash
cp .env.example .env
uv sync --extra dev
```

编辑 `.env`，使 PostgreSQL 容器和 `DATABASE_URL` 使用同一组账号密码：

```env
POSTGRES_DB=relink
POSTGRES_USER=relink
POSTGRES_PASSWORD=change-me

DATABASE_URL=postgresql+psycopg://relink:change-me@127.0.0.1:5432/relink
RELINK_ENV=development
RELINK_TIMEZONE=Asia/Shanghai
```

启动数据库并初始化 schema：

```bash
docker compose up -d
uv run alembic upgrade head
uv run relink db check
```

运行测试：

```bash
uv run pytest -q
```

## 可选：语义检索

Relink 仅在下列三个变量同时配置时调用 OpenAI-compatible embedding endpoint。三项均留空时，系统继续使用 PostgreSQL 全文关键词检索。

```env
EMBEDDING_BASE_URL=https://your-provider.example/v1
EMBEDDING_API_KEY=your-api-key
EMBEDDING_MODEL=your-embedding-model
```

配置后，为已有对象补充向量：

```bash
uv run relink embeddings backfill
```

不要将真实 API Key 提交到仓库或写入 Hermes 配置文件。

## 安装并启用 Pack

Pack 是独立 Python 包，按需从官方插件仓库安装：

```bash
uv pip install "git+https://github.com/poleHansen/relink-plugins.git#subdirectory=packs/ideas"
uv pip install "git+https://github.com/poleHansen/relink-plugins.git#subdirectory=packs/health"
```

Relink 通过 Python entry point 发现已安装 Pack，并从数据库读取启用状态。定义一次启用命令，再为需要使用的 Pack 写入或更新启用记录：

```bash
enable_pack() {
  PACK_ID="$1" \
  PACK_PACKAGE="$2" \
  PACK_SOURCE="$3" \
  uv run python - <<'PY'
import os
from importlib.metadata import version

from relink.plugins.protocol import PackInstallationRecord
from relink.settings import Settings
from relink.storage.db import create_engine
from relink.storage.repositories import SqlAlchemyPackInstallationRepository

SqlAlchemyPackInstallationRepository(create_engine(Settings().database_url)).save_installation(
    PackInstallationRecord(
        pack_id=os.environ["PACK_ID"],
        package_name=os.environ["PACK_PACKAGE"],
        package_version=version(os.environ["PACK_PACKAGE"]),
        source=os.environ["PACK_SOURCE"],
        source_revision=None,
        enabled=True,
        configuration={},
    )
)
PY
}

enable_pack ideas relink-pack-ideas "git+https://github.com/poleHansen/relink-plugins.git#subdirectory=packs/ideas"
enable_pack health relink-pack-health "git+https://github.com/poleHansen/relink-plugins.git#subdirectory=packs/health"
```

### 对话安装官方 Pack

Core 也提供以下 MCP 工具，允许通过 Hermes 对话查询和安装官方 Pack：

- `pack_list`：列出官方 catalog 中的 Pack，以及当前是否已安装和启用。
- `pack_install`：按 `pack_id` 安装并启用官方 Pack，例如 `ideas` 或 `health`。

对话安装只接受 `relink-plugins/catalog.toml` 中的 Pack，不执行任意 URL
或任意包名。安装成功后 Core 会在当前 MCP 进程中热加载 Pack，不要求手动
重启服务；当前对话可能需要发送下一条消息，或者由 MCP 客户端刷新工具列表。

## 接入 Hermes

先加载本地环境变量，再注册 MCP Server：

```bash
cd "$RELINK_HOME"
set -a
source .env
set +a

hermes mcp remove relink-cognitive 2>/dev/null || true
hermes mcp add relink-cognitive \
  --command "$RELINK_HOME/.venv/bin/relink-mcp" \
  --env DATABASE_URL="$DATABASE_URL" \
  --env EMBEDDING_BASE_URL="$EMBEDDING_BASE_URL" \
  --env EMBEDDING_API_KEY="$EMBEDDING_API_KEY" \
  --env EMBEDDING_MODEL="$EMBEDDING_MODEL" \
  --env RELINK_TIMEZONE="$RELINK_TIMEZONE" \
  --connect-timeout 20
```

检查注册和连通性：

```bash
hermes mcp list
hermes mcp test relink-cognitive
```

完整的 Hermes 配置、重注册与端到端验证说明见 [docs/operations/hermes-mcp.md](docs/operations/hermes-mcp.md)。

## MCP 工具

Core 默认提供：

- `service_health_check`
- `current_time`
- `cognitive_capture`
- `cognitive_search`
- `cognitive_related`
- `cognitive_get`
- `task_create`
- `task_list`
- `task_update`
- `pack_list`
- `pack_install`

启用 Idea Pack 后提供：

- `idea_capture`
- `idea_feasibility`
- `idea_related`

启用 Health Pack 后提供：

- `goal_create`
- `goal_update`
- `health_log`
- `health_check`

典型 Health 工作流是：使用 `goal_create` 建立健康目标，使用 `health_log` 保存当天饮食或运动，使用 `health_check` 获取营养分析和建议；由 Hermes 根据用户选择调用 `task_create` 创建关联任务，再使用 `task_update` 或 `task_list` 管理任务。

## 日常运维

```bash
# 查看数据库容器
docker compose ps

# 停止本地数据库，不删除数据卷
docker compose down

# 重新应用数据库迁移
uv run alembic upgrade head

# 检查 PostgreSQL 连接和基础 schema
uv run relink db check

# 运行 Core 测试
uv run pytest -q

```

## 设计边界

- Hermes 负责渠道、聊天会话、Cron 和消息投递。
- Relink Core 不依赖具体领域 Pack，也不承担领域规则。
- Pack 通过 Kernel API 保存和检索数据，不能直接依赖 Core 的 SQLAlchemy 模型。
- Action 和 Schedule 是供 Pack 工作流调用的通用 Kernel 能力，不作为默认 MCP 工具暴露。
