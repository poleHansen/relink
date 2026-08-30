# Relink Cognitive Infrastructure Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build Relink as a Hermes-connected personal cognitive backend with a stable Cognitive Kernel and a uniform plugin system. Idea, Health, Paper, and future domains are installed as Packs from the official `relink-plugins` repository; the Core does not statically depend on any concrete Pack.

**Architecture:** Hermes remains responsible for channels, sessions, model execution, built-in tools, and cron delivery. Relink Core provides the Cognitive Kernel, Plugin SDK, Plugin Registry, MCP Host, Action, and Schedule primitives. Packs are independently installable Python packages discovered through entry points; Packs own domain rules and adapters only translate external systems.

**Tech Stack:** Python 3.11, `uv`, the official MCP Python SDK with a version locked after Hermes compatibility testing, PostgreSQL with `pgvector`, SQLAlchemy 2.x, Alembic, `psycopg`, Docker Compose for local infrastructure, and `pytest`.

---

## Scope and Delivery Order

The full product is split into independent vertical slices:

1. Hermes and MCP connectivity
2. Cognitive Kernel and storage
3. Plugin SDK, Registry, and MCP Host
4. Official Idea and Health Packs in `relink-plugins`
5. Generic Action and configurable Schedule
6. Health daily proactive workflow through Hermes Cron
7. Paper Pack in `relink-plugins`
8. Proactive jobs for other Packs and automatic context
9. Optional paper reading workbench
10. Production deployment

Each slice must be usable and testable before the next slice starts. No Redis, Qdrant, Neo4j, Kafka, MinIO, or separate search engine is required for the first slice.

## Current Audit Status

2026-08-30 对当前仓库重新核对后，本计划的勾选状态以真实代码和可验证结果为准：

- 默认开发环境是 WSL/Linux，项目路径为 `/mnt/d/code/relink`，虚拟环境入口为 `.venv/bin/python` 和 `.venv/bin/relink-mcp`。
- 当前开发与验证均以 WSL/Linux 为准；安装后命令入口为 `.venv/bin/relink`、`.venv/bin/relink-mcp` 和 `.venv/bin/alembic`。
- `DATABASE_URL` 已连接到本地 PostgreSQL 后，迁移、存储集成测试、MCP stdio 往返和 `python -m relink.cli db check` 均可验证。
- 已实现 OpenAI-compatible embedding provider、`objects.embedding` 和 `embedding_model`；三项 `EMBEDDING_*` 配置齐全时执行语义检索并和关键词/关系候选合并，未配置时保持关键词检索。
- Idea Pack 和 Health Pack 已迁移到独立的 `relink-plugins/packs/ideas`、
  `relink-plugins/packs/health` 子包，并通过 `relink.packs` entry point 接入。
- Hermes MCP Inspector、Hermes 注册和真实聊天端到端闭环已完成验证。
- Health Task 闭环已实现：通用 Kernel 支持任务创建、查询和状态更新，Hermes 可将健康分析建议显式转换为 Goal 关联任务。
- Plugin SDK、Plugin Registry、Pack 启用状态和启动期 MCP 工具注册已实现；
  Idea 和 Health 均已按启用状态接入 `relink-plugins`。
- Action 和数据驱动 Schedule 基础层已实现；Health 主动工作流尚未实现。
- Paper Pack、Automatic Context、Production Deployment 均未开始。

## Current Plan Contract

本计划后续实现必须遵循以下约束：

- `relink` Core 仓库只包含 Kernel、Storage、Plugin SDK、Plugin Registry、
  MCP Host、Action 和 Schedule 等通用能力。
- 官方插件统一维护在独立的 `relink-plugins` Git 仓库中。
- `relink-plugins/packs/<pack_id>` 是独立 Python 包，拥有自己的
  `pyproject.toml`、entry point、依赖和测试。
- 用户只安装 Core，再按需从 Git URL 和 `subdirectory` 安装具体 Pack。
- 本地开发使用 side-by-side checkout + editable install，不把 Pack 复制进
  Core 仓库。
- Idea 和 Health 必须按插件迁移，不能先做一套 Core 内置 Pack 再保留兼容路径。
- Core 通过 `relink.packs` entry points 发现插件，并根据启用状态注册 MCP
  工具；Core 不得静态 import 具体 Pack。
- Pack 只能通过 Plugin SDK / Kernel API 访问 Core，不能直接依赖 Storage
  Model、Repository 实现或 MCP Server 私有状态。
- 插件安装、启用、禁用和升级在 MCP 进程重启后生效，第一阶段不做运行时热加载。
- Hermes Cron 负责触发和投递；Relink 负责 Schedule 判断、Action 持久化、
  去重、冷却、安静时段和消息内容。
- 自动上下文注入在主动工作流完成并经过召回评估后再考虑。

## Required Pre-Deployment Components

### Required

- Hermes installed and able to complete one normal chat
- One Hermes model provider configured
- One Hermes chat channel configured
- MCP support enabled in Hermes
- Python 3.11 and `uv`
- Docker Desktop for local PostgreSQL
- Git

### Optional at the Start

- Hermes web search or Tool Gateway for idea research
- Hermes PDF extraction for text-based papers
- A paper metadata provider
- A remote Linux host for always-on gateway deployment

### Explicitly Deferred

- Redis
- Qdrant or another separate vector database
- Neo4j
- Kafka or another message broker
- MinIO or S3-compatible object storage
- A general-purpose Web UI
- Automatic memory injection on every turn

## Environment Baseline

### Task 1: Verify Hermes Before Building Relink

**Files:**
- No repository files

- [x] **Step 1: Verify the Hermes installation**

Run:

```powershell
hermes --version
hermes setup
```

Expected: Hermes prints a version and starts the model setup flow if no provider is configured.

- [x] **Step 2: Run one normal chat**

Run:

```powershell
hermes chat
```

Send one message and verify a complete model response, then exit.

Expected: A normal response completes before any gateway, MCP, or cron debugging begins.

- [x] **Step 3: Verify the gateway channel**

Run:

```powershell
hermes gateway setup
```

Configure the first target chat platform and send a test message through it.

Expected: The same Hermes profile receives and sends a message through the chosen platform.

- [x] **Step 4: Record Hermes home and configuration paths**

Run:

```powershell
$env:HERMES_HOME
Get-Command hermes
```

Record the actual `config.yaml`, profile, and data directory used by the installation. Do not assume native Windows and WSL2 share the same Hermes data directory.

- [x] **Step 5: Verify built-in capabilities**

Verify the following from a chat session:

```text
session_search
read_file with a small PDF
web_search
cronjob
```

Expected: The capabilities that Relink will reuse are working before custom code is introduced.

### Task 2: Provision Local Infrastructure

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `docs/operations/local-development.md`

- [x] **Step 1: Define the local PostgreSQL service**

Use the official pgvector PostgreSQL image with a named volume. The first database is named `relink`.

Required environment variables:

```text
POSTGRES_DB=relink
POSTGRES_USER=relink
POSTGRES_PASSWORD=<local-only-password>
DATABASE_URL=postgresql+psycopg://relink:<password>@localhost:5432/relink
```

- [x] **Step 2: Add a health check**

The Compose service must run:

```text
pg_isready -U relink -d relink
```

Expected: Relink starts only after PostgreSQL reports ready.

- [x] **Step 3: Start PostgreSQL**

Run:

```powershell
docker compose up -d postgres
docker compose ps
```

Expected: The PostgreSQL container is healthy.

- [x] **Step 4: Enable pgvector for configured semantic retrieval**

The migration enables the `vector` extension. Semantic retrieval is used only when `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`, and `EMBEDDING_MODEL` are all configured.

- [x] **Step 5: Verify the connection**

Run the project's database health command after it exists:

```powershell
uv run relink db check
```

Expected: The command prints the database version and confirms that all required tables exist.

## Repository and Runtime

### Task 3: Scaffold the Python Project

**Files:**
- Create: `pyproject.toml`
- Create: `uv.lock`
- Create: `.env.example`
- Create: `src/relink/__init__.py`
- Create: `src/relink/settings.py`
- Create: `src/relink/cli.py`
- Create: `tests/test_settings.py`

- [x] **Step 1: Create a `uv` project**

Run:

```powershell
uv init --lib
```

Keep the package import path as `relink`.

- [x] **Step 2: Add dependencies**

Add:

```text
mcp
sqlalchemy
alembic
psycopg[binary]
pydantic-settings
pytest
pytest-asyncio
```

The MCP SDK major version must be selected after testing against the installed Hermes MCP client and then locked in `uv.lock`. Do not use an unbounded latest dependency.

- [x] **Step 3: Define settings**

The settings object reads:

```text
DATABASE_URL
EMBEDDING_BASE_URL
EMBEDDING_API_KEY
EMBEDDING_MODEL
RELINK_ENV
RELINK_TIMEZONE
```

The settings object must fail at startup when `DATABASE_URL` is absent or only part of the embedding configuration group is present.

- [x] **Step 4: Add the settings test**

Test that missing required settings fail and valid environment variables produce a typed settings object.

- [x] **Step 5: Verify the runtime**

Run:

```powershell
uv sync
uv run pytest tests/test_settings.py -q
```

Expected: The test passes and the lockfile is generated.

## Cognitive Kernel and Storage

### Task 4: Create the Initial Database Model

**Files:**
- Create: `src/relink/storage/db.py`
- Create: `src/relink/storage/models.py`
- Create: `src/relink/storage/repositories.py`
- Create: `alembic.ini`
- Create: `migrations/env.py`
- Create: `migrations/versions/0001_initial_schema.py`
- Create: `tests/integration/test_database_schema.py`

- [x] **Step 1: Define the first tables**

Create only these tables:

```text
subjects
sources
objects
relations
analyses
goals
tasks
actions
```

The important fields are:

```text
objects:
  id
  subject_id
  kind
  namespace
  content
  metadata_json
  status
  embedding
  embedding_model
  created_at
  updated_at

sources:
  id
  source_type
  external_id
  uri
  raw_content
  metadata_json
  created_at

relations:
  source_object_id
  target_object_id
  relation_type
  confidence
  evidence_object_id
  created_at
```

All user-owned data must have a `subject_id`. Every derived object must be able to point to a source.

- [x] **Step 2: Add full-text and vector support**

Use PostgreSQL full-text search for keyword retrieval and pgvector for semantic retrieval. The vector write path and MCP provider wiring are present; the provider remains optional so an unconfigured deployment stays keyword-only.

- [x] **Step 3: Create the migration**

Run:

```powershell
uv run alembic upgrade head
```

Expected: All initial tables and indexes exist in a clean database.

- [x] **Step 4: Add the schema integration test**

The test must:

1. connect to the configured database;
2. confirm the keyword and vector retrieval schema;
3. insert one source and one object;
4. insert one relation;
5. roll back or remove test data.

- [x] **Step 5: Verify migration repeatability**

Run:

```powershell
uv run alembic downgrade base
uv run alembic upgrade head
uv run pytest tests/integration/test_database_schema.py -q
```

Expected: The schema can be recreated from zero.

### Task 5: Implement Kernel Ports and Services

**Files:**
- Create: `src/relink/kernel/objects.py`
- Create: `src/relink/kernel/relations.py`
- Create: `src/relink/kernel/retrieval.py`
- Create: `src/relink/kernel/analysis.py`
- Create: `src/relink/kernel/workflows.py`
- Create: `src/relink/kernel/ports.py`
- Create: `src/relink/kernel/services.py`
- Modify: `src/relink/storage/repositories.py`
- Create: `tests/unit/kernel/test_capture.py`
- Create: `tests/unit/kernel/test_retrieval.py`
- Create: `tests/unit/kernel/test_relations.py`
- Create: `tests/unit/kernel/test_analysis.py`
- Create: `tests/unit/kernel/test_workflows.py`
- Create: `tests/test_kernel_storage.py`

- [x] **Step 1: Define ports**

The kernel must depend on interfaces for:

```text
ObjectRepository
RelationRepository
EmbeddingProvider
SearchProvider
SourceRepository
Clock
```

The kernel must not import Hermes or any domain package.

- [x] **Step 2: Implement source-preserving capture**

`capture` must:

1. create a source;
2. create an object referencing that source;
3. return the object identifier;
4. enrich with an embedding after source and object persistence when the provider is configured.

- [x] **Step 3: Implement hybrid retrieval**

Retrieval must combine:

```text
keyword candidates
semantic candidates
metadata filters
relation expansion
```

The implementation uses PostgreSQL full-text search, optional vector similarity, and optional relation expansion, with weighted ranking in Python. It returns source references with every result and falls back to keyword results if the provider fails.

- [x] **Step 4: Implement relation creation**

Relations must be directed, typed, confidence-scored, and optionally linked to evidence.

- [x] **Step 5: Implement analysis persistence**

An analysis must store:

```text
subject_object_ids
question
answer
evidence_object_ids
model_metadata
created_at
```

- [x] **Step 6: Run kernel tests**

Run:

```powershell
uv run pytest tests/unit/kernel -q
```

Expected: Capture, retrieval, relation, and analysis tests pass without Hermes.

Verification completed:

```text
24 passed
```

The SQLAlchemy adapter now implements the same Kernel ports for PostgreSQL and
the generic MCP tools call `CognitiveKernel` instead of issuing SQL directly.

## MCP Integration

### Task 6: Build the Initial Cognitive MCP Server

**Files:**
- Modify: `src/relink/mcp_server.py`
- Create: `tests/unit/test_mcp_kernel_adapter.py`
- Modify: `docs/operations/hermes-mcp.md`

- [x] **Step 1: Expose the first tools**

Expose only:

```text
cognitive_capture
cognitive_search
cognitive_related
cognitive_get
```

Do not expose SQL, arbitrary database queries, or internal repository methods.
The four generic tools delegate to `CognitiveKernel`; SQLAlchemy remains behind
the storage adapter.

- [x] **Step 2: Define structured tool results**

Every tool result must include:

```text
status
object_ids
summary
sources
next_actions
```

Errors must be user-readable and must not expose database credentials or stack traces.

- [x] **Step 3: Support local stdio**

Run the server with stdio for local Hermes development.

Expected: Hermes launches the MCP process and discovers the four tools.

- [x] **Step 4: Test through the MCP inspector**

Run the MCP SDK's development inspector against the server.

Expected: Tool schemas validate and each tool can be called without Hermes.

- [x] **Step 5: Register the server in Hermes**

Add one local server entry to Hermes `config.yaml` using the actual absolute command path and project working directory. Expose only the four initial tools.

Current status: the active Hermes installation has been registered and verified successfully.

- [x] **Step 6: Verify the end-to-end loop**

Use the chat channel to perform:

```text
记住：我想研究个人认知助手
搜索我之前记录的相关想法
找出与它相关的历史想法
```

Expected: Hermes calls the MCP tools, Relink persists data, and the final reply includes references to stored sources.

## Plugin System and Official Packs

### Task 6A: Introduce the Plugin SDK, Registry, and MCP Host

**Files:**
- Create: `src/relink/plugins/protocol.py`
- Create: `src/relink/plugins/registry.py`
- Create: `src/relink/plugins/host.py`
- Create: `tests/unit/plugins/test_registry.py`
- Modify: `src/relink/mcp_server.py`
- Modify: `src/relink/runtime.py`

- [x] **Step 1: Define the public Pack protocol**

Define `PackManifest`, `PackContext`, and the plugin factory contract. The public
context may expose Kernel and future Action/Schedule services, but must not expose
SQLAlchemy models or private MCP server state.

- [x] **Step 2: Discover installed Packs through entry points**

Load the `relink.packs` entry-point group. A broken or incompatible Pack must
produce a readable error and must not prevent Core health checks from starting.

- [x] **Step 3: Add Pack enablement state**

Persist installed source, package version, source revision, enabled state, and
configuration in Core-owned storage. Installation itself is performed by the
environment/CLI, while enablement is controlled by Relink.

- [x] **Step 4: Register tools only for enabled Packs**

The MCP Host loads enabled Packs before the MCP transport starts. The first
implementation takes effect after process restart; no runtime hot reload is
required.

- [x] **Step 5: Test the empty-Core and plugin-loaded modes**

Core must start with zero Packs. A separately installed test Pack must be
discoverable, enableable, and able to register one MCP tool without direct
Storage access.

Current status: Core now provides `relink.plugins` protocol, entry-point
discovery for the `relink.packs` group, `pack_installations` enablement
storage, and startup registration through the MCP server. Verification on the
current workspace: `30 passed`; configured PostgreSQL is at
`0004_add_pack_installations (head)`.

### Task 7: Migrate the Idea Pack to the Official Plugin Repository

**Repository:** `relink-plugins`

**Files:**
- Create: `packs/ideas/pyproject.toml`
- Move: `src/relink/domains/ideas/*` to `relink-plugins/packs/ideas`
- Move: Idea unit and integration tests to the plugin repository
- Modify: Core plugin registration tests

The checked steps below describe the completed legacy Idea implementation.
They are preserved as historical behavior requirements; the migration steps
below are the remaining work.

- [x] **Step 1: Define idea types**

Use the kernel object model for:

```text
idea
idea_note
idea_analysis
idea_evidence
```

- [x] **Step 2: Implement idea capture policy**

The policy must preserve original text, create a concise summary, assign tags, and record uncertainty rather than inventing missing facts.

- [x] **Step 3: Implement evidence-backed feasibility analysis**

The workflow must:

1. retrieve related internal objects;
2. request external research through Hermes built-in web tools;
3. accept external findings returned by Hermes and save them as sources;
4. save an analysis linked to those sources;
5. return concrete next actions.

Current status: the tool accepts `answer`, supplied `evidence`, and `next_actions`, persists them with relations, and includes explicitly related Idea objects in the analysis context. Hermes performs external search before calling the tool.

- [x] **Step 4: Add the idea tools**

Expose:

```text
idea_capture
idea_feasibility
idea_related
```

These tools must call the Idea Pack, not bypass it with direct SQL.

- [x] **Step 5: Run the vertical slice**

Run:

```powershell
uv run pytest tests/unit/domains/test_ideas.py tests/integration/test_idea_flow.py -q
```

Expected: A stored idea can be recalled, related, analyzed, and traced to evidence.

Current status: PostgreSQL-backed Idea tests and the Hermes Idea flow have been verified successfully.

Migration requirements:

- [x] **Step 6: Add the Idea Pack manifest and entry point**
- [x] **Step 7: Replace direct Core imports with Plugin SDK imports**
- [x] **Step 8: Install the Pack locally in editable mode and verify MCP tools**
- [x] **Step 9: Remove the legacy `src/relink/domains/ideas` implementation from Core**

Current status: `relink-pack-ideas` now lives in
`relink-plugins/packs/ideas`, exposes `ideas = relink_pack_ideas.plugin:create_pack`
through the `relink.packs` entry-point group, and registers
`idea_capture`, `idea_feasibility`, and `idea_related` only when the Pack is
enabled. The local development database has an enabled `ideas` Pack record for
verification. `relink-pack-ideas` requires `relink>=0.2.0`, the first Core
version with the Plugin SDK. Verification on the current workspace:
Core `31 passed`; Idea Pack `5 passed`.

## Health and Planning Pack

### Task 8: Migrate the Health Pack to the Official Plugin Repository

**Repository:** `relink-plugins`

**Files:**
- Create: `packs/health/pyproject.toml`
- Move: `src/relink/domains/health/*` to `relink-plugins/packs/health`
- Move: Health unit and integration tests to the plugin repository
- Modify: Core plugin registration tests

- [x] **Step 1: Define the Health domain mapping**

Use:

```text
health_goal
health_log
meal_log
exercise_log
health_analysis
```

Current status: `meal_log`, `exercise_log`, and `health_log` are stored as
cognitive objects. Health goals are stored through the generic Goal API, not as
`objects.kind = health_goal`; `health_analysis` is stored through the generic
Analysis API, not as a source-linked cognitive object. This mapping is the
required behavior for the plugin migration.

- [x] **Step 2: Define required user profile inputs**

Store explicit user-provided values for:

```text
age
sex
height
weight
activity_level
health_goal
dietary_constraints
```

Do not infer missing medical or personal data silently.

- [x] **Step 3: Implement daily logging**

The workflow must accept natural-language chat messages, preserve the original message, and create structured logs with uncertainty where quantities are unknown.

- [x] **Step 4: Implement nutrition analysis**

Return estimates with assumptions and missing data. The output must distinguish calculation from medical advice and must not claim clinical diagnosis.

- [x] **Step 5: Add plan tools**

Expose:

```text
goal_create
goal_update
health_log
health_check
```

- [x] **Step 6: Run health tests**

Run:

```powershell
uv run pytest tests/unit/domains/test_health.py tests/integration/test_health_flow.py -q
```

Expected: A goal can receive daily logs and produce a reproducible analysis.

Current status: PostgreSQL-backed Health tests and the Hermes Health flow have been verified successfully.

Migration requirements:

- [x] **Step 7: Add the Health Pack manifest and entry point**
- [x] **Step 8: Replace direct Core imports with Plugin SDK imports**
- [x] **Step 9: Install the Pack locally in editable mode and verify MCP tools**
- [x] **Step 10: Remove the legacy `src/relink/domains/health` implementation from Core**

Current status: `relink-pack-health` now lives in
`relink-plugins/packs/health`, exposes `health =
relink_pack_health.plugin:create_pack` through the `relink.packs` entry-point
group, and registers `goal_create`, `goal_update`, `health_log`, and
`health_check` only when the Pack is enabled. The Core no longer imports or
contains the legacy Health domain. Verification on the current workspace:
Core `28 passed`; Health Pack `5 passed`; configured PostgreSQL MCP flow
returned `ok` for goal creation, logging, health analysis, goal update, and
Goal-linked task creation.

### Task 8A: Add reusable Goal-linked task tools

The Cognitive Kernel exposes generic task creation, listing, and updates through
`task_create`, `task_list`, and `task_update`. Health recommendations remain
`next_actions` until Hermes explicitly creates the selected tasks, preventing
implicit duplicates when a health check is repeated.

Current status: Task unit, PostgreSQL integration, runtime wiring, MCP delegation, MCP stdio round-trip, and the complete configured PostgreSQL test suite have been verified successfully (`73 passed`).

## Action and Schedule

### Task 9: Add Generic Action and Configurable Schedule Infrastructure

**Files:**
- Modify: `src/relink/kernel/models.py`
- Modify: `src/relink/kernel/ports.py`
- Modify: `src/relink/kernel/services.py`
- Modify: `src/relink/storage/models.py`
- Modify: `src/relink/storage/repositories.py`
- Create: `migrations/versions/0005_add_actions_and_schedules.py`
- Create: `tests/unit/kernel/test_actions.py`
- Create: `tests/unit/kernel/test_schedules.py`
- Create: `tests/test_action_persistence.py`
- Create: `tests/test_schedule_persistence.py`

- [x] **Step 1: Define Action records and repository operations**

Extend the existing `actions` table rather than creating a second Action table.
Support pending, delivered, suppressed, and failed states, with payload,
`pack_id`, `workflow_id`, `dedup_key`, schedule time, execution time, and
failure reason. Repeated creation with the same subject and deduplication key
must be idempotent.

- [x] **Step 2: Define Schedule records and repository operations**

Store subject, Pack, workflow, enabled state, timezone, schedule rule, quiet
hours, cooldown, and configuration. Do not hard-code a Health schedule in Core.

- [x] **Step 3: Add Kernel services and validation**

Expose generic creation, due-schedule lookup, suppression, delivery/failure
updates, and configuration updates through ports. The Kernel records Action
state and applies policies; Hermes remains responsible for Cron triggering and
message delivery.

- [x] **Step 4: Add focused persistence and policy tests**

Cover idempotency, cooldown, quiet hours, subject isolation, disabled schedules,
and readable failure states.

Current status: the existing `actions` table now stores Pack/workflow identity,
deduplication keys, delivery failure reasons, and supports concurrent-safe
idempotent creation per Subject. The new `schedules` table stores
configuration, quiet hours, cooldown, and an explicit `next_run_at` cursor for
due lookup; `schedule_rule` is persisted but is not interpreted by Core. Kernel
unit and PostgreSQL persistence tests pass, and the database is at
`0005_add_actions_and_schedules (head)`.

## Proactive and Automatic Context

### Task 11: Implement the Health Daily Proactive Workflow

**Repository:** `relink-plugins`

**Files:**
- Create: `packs/health/src/relink_pack_health/proactive.py`
- Create: `packs/health/src/relink_pack_health/schedules.py`
- Create: `packs/health/tests/test_proactive.py`
- Create: `docs/operations/cron.md`

- [ ] **Step 1: Define candidate generation**

The first workflow generates candidates only from the existing Health daily
check:

```text
nutrition gaps
```

- [ ] **Step 2: Apply interruption policy**

Before sending, apply:

```text
importance threshold
deduplication
cooldown
quiet hours
user preference
```

- [ ] **Step 3: Register Hermes Cron jobs**

Register a user-configurable Health daily review job through Hermes Cron. The
schedule, timezone, quiet hours, and cooldown come from the Core Schedule record;
the job is not hard-coded to a fixed clock time. Hermes invokes the enabled
Health Pack workflow through MCP and delivers the returned message.

- [ ] **Step 4: Test delivery**

Run a test job manually through Hermes and verify the output reaches the configured chat platform. The workflow must be exercised through the installed Health Pack, not through a Core health module.

- [ ] **Step 5: Add no-agent jobs only for deterministic tasks**

Use no-agent mode only for deterministic scripts such as database backup checks. LLM-based reflection and recommendation remain Agent sessions.

## Paper Pack

### Task 12: Build the Paper Pack in the Official Plugin Repository

**Repository:** `relink-plugins`

**Files:**
- Create: `packs/paper/pyproject.toml`
- Create: `packs/paper/src/relink_pack_paper/`
- Create: `packs/paper/tests/`
- Create: `docs/operations/papers.md`

- [ ] **Step 1: Define paper objects**

Use:

```text
paper
paper_section
paper_note
paper_claim
paper_citation
reading_event
review_collection
```

- [ ] **Step 2: Preserve source files**

Store uploaded PDFs under `RELINK_DATA_DIR/papers/<paper_id>/source.pdf` and record the path plus checksum in the database.

- [ ] **Step 3: Use Hermes document extraction first**

Start with text-based PDF extraction through Hermes. Add OCR only after a real scanned-paper test fails.

- [ ] **Step 4: Chunk and index extracted content**

Store chunks as source-linked objects with page and section metadata. Generate embeddings only after the extracted text is accepted.

- [ ] **Step 5: Implement paper retrieval**

Support:

```text
paper keyword search
paper semantic search
section retrieval
claim retrieval
citation relation lookup
```

- [ ] **Step 6: Implement review workflow**

The workflow must assemble selected papers, retrieve relevant sections, produce a structured synthesis, and preserve claims and citations as evidence.

- [ ] **Step 7: Run paper tests**

Run:

```powershell
uv run pytest packs/paper/tests -q
```

Expected: A PDF can be ingested, searched, summarized, and included in a traceable review collection.

## Automatic Context

### Task 13: Add Automatic Context Only After Evaluation

**Files:**
- Create: `src/relink/integrations/hermes_memory.py`
- Create: `tests/integration/test_context_injection.py`
- Modify: `docs/architecture.md`

- [ ] **Step 1: Build a missed-recall evaluation set**

Collect at least 20 real queries where the expected related objects are known.

- [ ] **Step 2: Measure MCP-only recall**

Run the queries with the explicit MCP workflow and record:

```text
whether the correct object was recalled
whether the source was returned
whether irrelevant context was added
```

- [ ] **Step 3: Add a Hermes Memory Provider or Context Hook only if needed**

The adapter may prefetch relevant context before a model call, but it must remain a thin adapter over the Cognitive Kernel retrieval port.

- [ ] **Step 4: Re-run the evaluation**

Keep the adapter only if recall improves without unacceptable irrelevant context or latency.

## Optional Paper Workbench

### Task 14: Build the Paper UI After Chat Workflows Work

**Files:**
- Create: `paper-workbench/`
- Create: `docs/operations/paper-workbench.md`

- [ ] **Step 1: Keep the UI paper-specific**

The workbench may provide PDF viewing, page notes, highlights, citation browsing, and review collection editing. It must not reimplement chat, Hermes sessions, or the Cognitive Kernel.

- [ ] **Step 2: Use the same backend**

All reads and writes must go through the Paper Pack or its backend ports. The workbench must not write directly to PostgreSQL tables.

- [ ] **Step 3: Test cross-surface consistency**

A note created in the workbench must be searchable from Hermes chat, and a paper-related object created in Hermes must appear in the workbench.

## Production Deployment

### Task 15: Package the Services

**Files:**
- Create: `Dockerfile`
- Modify: `docker-compose.yml`
- Create: `.dockerignore`
- Create: `docs/operations/production.md`

- [ ] **Step 1: Use stdio locally and Streamable HTTP remotely**

Local development uses Hermes launching the MCP process over stdio. An always-on deployment uses a Streamable HTTP MCP endpoint behind an authenticated private network.

- [ ] **Step 2: Define the production services**

Start with:

```text
hermes-gateway
relink-cognitive
postgres
```

Do not add a reverse proxy, Redis, or worker broker until a concrete requirement appears.

- [ ] **Step 3: Add persistent volumes**

Persist:

```text
Hermes home
PostgreSQL data
Relink paper data directory
```

- [ ] **Step 4: Add backups**

Back up:

```text
PostgreSQL logical dump
paper source files
Hermes configuration and profile data
```

The backup documentation must include restore commands and a monthly restore test.

- [ ] **Step 5: Add operational checks**

Verify:

```text
database health
MCP health
Hermes gateway health
cron job status
paper storage capacity
last successful backup
```

## Verification Gates

Before calling a phase complete:

- `uv run pytest -q` passes;
- database migrations work from an empty database;
- MCP tools work through the MCP inspector;
- the same MCP tools work through Hermes;
- source references are returned with derived content;
- failure messages are user-readable;
- no secret is stored in the repository;
- the phase works through the actual configured chat channel.

## Final Acceptance Flow

The first complete release is accepted only when this conversation works:

```text
用户：记住，我想做一个基于 Hermes 的个人认知助手
Hermes：调用 cognitive_capture
Relink：保存原文、提取摘要、记录来源
Hermes：确认已记录

用户：我以前有哪些类似想法？
Hermes：调用 cognitive_search / cognitive_related
Relink：返回相关对象和来源
Hermes：总结关系

用户：分析这个想法的可行性
Hermes：使用 Idea Pack 和 Web 工具
Relink：保存分析、证据和下一步任务
Hermes：返回带依据的结果
```

