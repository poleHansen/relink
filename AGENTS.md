# Relink 项目规范

## 项目定位

Relink 是基于 Hermes 的个人认知基础设施，不重新实现聊天软件接入、聊天网关、会话管理或普通聊天 Web UI。

Hermes 负责：

- 聊天软件接入和消息收发
- Agent 运行、推理和工具调用
- 会话和聊天记录
- 文件、网页等基础工具
- 定时任务和主动消息

Relink 负责：

- 通用认知内核
- 长期记忆、关键词检索和可选语义检索
- 对象关系和来源证据
- 目标、计划、任务和工作流
- 领域适配包

完整设计见 [docs/architecture.md](docs/architecture.md)。涉及架构或新功能时，必须先阅读该文档。

## 开发环境

本项目默认使用 WSL/Linux 环境开发和验证，不使用 Windows 原生虚拟环境。

默认路径：

```text
/mnt/d/code/relink
```

默认 Python 和命令入口：

```text
.venv/bin/python
.venv/bin/relink
.venv/bin/relink-mcp
.venv/bin/alembic
```

在 Windows PowerShell 中执行项目命令时，优先通过 WSL 调用：

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest -q"
```

不要查找或假设存在 `.venv\Scripts\python.exe`、`.venv\Scripts\relink-mcp.exe` 等 Windows 虚拟环境入口。当前仓库中的 `.venv` 是 WSL/Linux 虚拟环境。

数据库和 Hermes MCP 注册路径也以 WSL 为准：

```text
/mnt/d/code/relink/.venv/bin/relink-mcp
```

## 强制架构边界

系统分为三层：

```text
Hermes / 外部系统
        ↓
Integration Adapters
        ↓
Domain Packs
        ↓
Cognitive Kernel
        ↓
Storage / Connectors
```

### Cognitive Kernel

内核只提供与领域无关的能力：

- 对象保存和生命周期管理
- 检索和上下文构建
- 关系和来源证据
- 分析结果
- 目标、任务和工作流
- 行动和触发

内核不得依赖 Hermes，也不得依赖具体领域。

### Domain Packs

领域包提供领域对象、规则、分析策略、关系类型、工作流和外部连接器。

领域包可以依赖内核，但内核不能反向依赖领域包。新增领域应优先新增领域包，不修改内核中的领域分支。

### Integration Adapters

适配器只负责连接外部系统和转换数据格式，例如 Hermes MCP、Hermes Memory Provider、Hermes Cron、PDF、网页和第三方数据源。

适配器不得承载领域业务逻辑。

## 数据原则

- 原始输入必须保留，并记录来源。
- 聊天历史由 Hermes 管理；Relink 只保存认知对象及其来源引用。
- 不把所有数据都当作 Memory，区分 Artifact、Observation、Knowledge、Goal、Task、Analysis、Relation、Evidence 和 Action。
- 分析结果必须尽量保留依据和来源，避免只有不可追溯的自然语言结论。
- 用户画像是从长期数据生成的视图，不是唯一事实来源。
- 结构化领域数据与向量检索可以共存，但不能用向量检索替代明确的业务状态。

## 扩展规则

新增功能时依次判断：

1. 是否是通用能力？是则进入 Cognitive Kernel。
2. 是否是领域规则或领域工作流？是则进入 Domain Pack。
3. 是否是外部系统连接？是则进入 Integration Adapter。
4. 是否只是 Hermes 的对话行为？优先使用 Skill、Prompt 或 Hermes 原生扩展。

第一阶段可以部署一个统一 MCP Server，但内部必须保持领域边界。只有出现独立部署、权限隔离或独立扩展的实际需求时，才拆分 MCP Server。

## 简洁性要求

- 不 Fork Hermes 核心。
- 不重复实现 Hermes 已有的聊天、会话、定时和基础工具能力。
- 不为每个新场景复制一套记忆系统。
- 不在内核堆叠领域 `if/else`。
- 不为了理论上的未来需求提前引入复杂的消息队列、图数据库或多套存储。
- 新抽象必须消除真实重复，否则保持简单实现。

## Git 操作

- Codex 不自动执行 `git add`、`git commit`、`git merge`、`git push` 或创建 Pull Request。
- Git 提交和分支集成由用户手动完成。
- Codex 可以查看 Git 状态、差异和日志，并在完成修改后报告建议的提交内容。

