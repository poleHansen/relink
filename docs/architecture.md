# Relink 架构设计

## 1. 项目定位

Relink 不是一个新的聊天软件，也不是 Hermes 的分支版本。

Relink 是运行在 Hermes 之上的个人认知基础设施：

```text
Hermes = Agent Runtime / Communication Layer
Relink = Personal Cognitive Infrastructure
```

用户通过 Hermes 已有的聊天软件与 Agent 交流。Relink 提供长期记忆、知识关联、计划管理、领域分析和主动认知能力。

论文阅读可以拥有独立的文件或 Web 工作台，但它与聊天软件共享同一套认知数据和后端能力，不形成第二套 Agent 系统。

## 2. 总体架构

```text
聊天软件 / 文件 / 网页 / 外部服务
                ↓
             Hermes
      ├── 渠道和消息收发
      ├── Agent 运行和工具调用
      ├── Session 和聊天历史
      ├── 文件、网页等基础工具
      └── Cron 和主动消息
                ↓
      Integration Adapters
      ├── MCP Adapter
      ├── Memory / Context Adapter
      ├── Cron Adapter
      ├── File / PDF Adapter
      └── External Service Adapters
                ↓
          Domain Packs
      ├── Idea Pack
      ├── Health Pack
      ├── Paper Pack
      └── Future Domain Packs
                ↓
         Cognitive Kernel
      ├── Object Store
      ├── Retrieval Engine
      ├── Relation and Provenance
      ├── Evidence Store
      ├── Workflow Engine
      └── Action Dispatcher
                ↓
       Structured Storage / Index
```

依赖方向必须保持为：

```text
外部系统 → 适配器 → 领域包 → 认知内核 → 存储和索引
```

认知内核不得反向依赖 Hermes 或任何具体领域。

## 3. Cognitive Kernel

Cognitive Kernel 是 Relink 最稳定的部分，负责提供跨领域通用能力。

### 3.1 核心对象

核心对象不是单一的 Memory，而是几类可以组合的对象：

| 对象 | 含义 | 示例 |
| --- | --- | --- |
| Artifact | 外部原始内容 | 聊天、论文、文件、网页 |
| Observation | 发生过的事实或观察 | 一顿饭、一次阅读、一个想法 |
| Knowledge | 从内容中提炼出的知识 | 用户偏好、研究结论 |
| Goal | 想达成的目标 | 减脂、完成文献综述 |
| Task | 为目标执行的行动 | 查论文、记录饮食 |
| Analysis | 对对象的推理结果 | 可行性分析、营养分析 |
| Relation | 对象之间的关系 | 相关、支持、冲突、引用 |
| Evidence | 结论依据 | 原文、论文、网页、数据 |
| Action | 对外产生的行动 | 提醒、推送、创建任务 |

领域包可以定义更具体的类型，但必须建立在这些通用对象之上。

### 3.2 通用能力

内核提供：

- 保存原始对象和结构化对象
- 对象状态和生命周期管理
- 关键词、语义和混合检索；语义检索仅在 OpenAI-compatible embedding provider 完整配置时启用
- 对象关系管理
- 来源和证据追踪
- 上下文构建
- 分析结果保存
- 目标、任务和工作流状态管理
- 行动创建和触发

内核不负责判断：

- 哪些食物适合减脂
- 哪篇论文值得阅读
- 一个想法是否有商业价值
- 某个领域应该如何分析

这些属于领域规则。

### 3.3 通用处理流水线

```text
Capture
  ↓
Preserve Source
  ↓
Normalize
  ↓
Enrich
  ↓
Store and Index
  ↓
Retrieve and Relate
  ↓
Reason and Analyze
  ↓
Create Workflow or Action
```

原始输入必须先保存，再进行异步提取、分类、摘要和关联，避免分析失败时丢失用户原话。

## 4. Domain Packs

Domain Pack 是领域适配层，不是另一套独立系统。

每个领域包负责：

1. 定义领域对象和元数据；
2. 定义输入提取规则；
3. 定义领域分析策略；
4. 定义关系类型；
5. 定义领域工作流；
6. 提供需要的外部连接器；
7. 将领域能力暴露给 Hermes。

### 4.1 Idea Pack

```text
想法
  ↓
分类和摘要
  ↓
查找相关想法
  ↓
搜索外部资料
  ↓
可行性分析
  ↓
保存证据和下一步行动
```

### 4.2 Health Pack

```text
饮食 / 运动 / 体重记录
  ↓
关联健康目标
  ↓
营养和进度分析
  ↓
更新计划
  ↓
生成提醒或下一步行动
```

### 4.3 Paper Pack

```text
论文文件
  ↓
文本和结构提取
  ↓
章节、方法、结论和引用
  ↓
阅读笔记和研究问题
  ↓
用户研究画像
  ↓
论文推荐和综述工作流
```

### 4.4 新增领域

新增学习、项目管理、财务或其他功能时，优先新增对应 Domain Pack：

```text
New Domain Pack
├── Domain Types
├── Extraction Policy
├── Analysis Policy
├── Relation Types
├── Workflows
└── Connectors
```

不能在 Cognitive Kernel 中增加大量领域判断分支。

## 5. Integration Adapters

Integration Adapter 负责把 Hermes 或其他外部系统接入 Relink。

### 5.1 MCP Adapter

MCP 是 Hermes 调用 Relink 能力的接口，不是 Relink 的核心。

内部核心 API 可以通用，但对 Hermes 暴露的工具可以保持领域语义清晰：

```text
内部能力：
record_capture
record_search
relation_create
analysis_run
workflow_update
action_schedule

领域工具：
idea_feasibility
nutrition_check
paper_search
review_build
```

领域工具最终仍然调用 Cognitive Kernel 和 Domain Pack。

### 5.2 Memory / Context Adapter

当需要自动将相关长期记忆注入每轮上下文时，通过 Hermes 的 Memory Provider 或 Context Hook 接入。

这与普通 MCP Tool 不同：

- MCP Tool：Agent 根据当前任务主动调用；
- Memory Adapter：在模型调用前准备相关上下文。

第一阶段不应提前实现复杂的自动注入，先验证显式检索是否满足实际使用，再根据遗漏情况增加自动注入。

### 5.3 Cron Adapter

主动推荐、每日总结、周期性计划检查由 Hermes Cron 触发。

Cron 负责：

- 到时间启动任务；
- 将任务交给 Hermes；
- 把结果投递到聊天渠道。

Domain Pack 负责：

- 查询什么数据；
- 如何判断是否值得提醒；
- 生成什么内容；
- 是否去重和限频。

### 5.4 文件和外部服务适配器

文件、PDF、网页、论文数据库、日历等外部系统都通过适配器接入。

适配器只负责：

- 读取外部数据；
- 转换为内部对象；
- 保存来源；
- 调用领域包或内核能力。

适配器不能直接修改核心业务状态。

## 6. 四类执行路径

系统需要区分四种路径：

### 对话调用

```text
聊天软件 → Hermes → MCP Tool → Domain Pack → Kernel
```

用于记录想法、查询记忆、执行分析和更新计划。

### 自动上下文

```text
Hermes Context Hook → Retrieval → Kernel → 上下文
```

用于在模型回答前注入相关记忆。

### 后台任务

```text
Hermes Cron → Worker / Domain Pack → Kernel
```

用于每日总结、论文推荐、计划检查和主动提醒。

### 文件工作流

```text
文件 / PDF → File Adapter → Domain Pack → Kernel
```

用于论文阅读、文档分析和知识沉淀。

## 7. 部署和拆分策略

第一阶段可以部署为：

```text
一个 Cognitive MCP Server
内部包含多个 Domain Pack
```

这是部署简化，不是领域耦合。

当出现以下情况时再拆分：

- 领域需要独立部署；
- 领域需要独立权限；
- 领域依赖完全不同；
- 领域需要单独扩展或独立发布；
- 单体 MCP 已经影响维护。

拆分 MCP Server 时，Cognitive Kernel 的内部接口不应改变。

## 8. 新功能判断规则

实现新功能前依次判断：

1. 这是通用的保存、检索、关联、工作流或行动能力吗？是则进入 Kernel。
2. 这是某个领域的规则、对象或流程吗？是则进入 Domain Pack。
3. 这是连接 Hermes、文件、网页或第三方服务吗？是则进入 Adapter。
4. 这是单纯的对话行为吗？优先使用 Hermes Skill、Prompt 或原生扩展。

## 9. 当前架构结论

Relink 的正式架构定义为：

```text
Hermes Runtime
    +
Integration Adapters
    +
Domain Packs
    +
Cognitive Kernel
```

核心原则：

- Hermes 负责运行和交互；
- Kernel 负责通用认知能力；
- Domain Pack 负责领域理解；
- Adapter 负责外部连接；
- 原始数据、来源和证据必须保留；
- 新功能优先新增领域包，不修改核心；
- 先实现真实闭环，再根据重复模式抽象；
- 不 Fork Hermes，不重复实现 Hermes 已有能力。

