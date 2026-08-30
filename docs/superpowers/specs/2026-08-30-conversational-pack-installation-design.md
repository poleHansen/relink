# 对话式 Pack 安装设计

## 目标

通过 Core 暴露 MCP 工具，让用户在 Hermes 对话中查询官方 Pack，并按 `pack_id` 安装和启用想要的 Pack。安装完成后在当前 MCP 进程中热加载 Pack，用户无需手动重启 MCP Server。

## 范围

本次只支持官方 `relink-plugins` 仓库中的 Pack，不支持任意 Git URL、任意 PyPI 包或用户输入的安装命令。

不修改 Cognitive Kernel，不新增领域判断，不在运行中的 MCP 会话实现动态卸载或升级。Pack 工具集合仍由 Plugin Host 管理。

## 架构

新增 `relink.plugins.catalog` 模块，负责：

1. 从固定官方地址读取 `catalog.toml`；
2. 用标准库 `tomllib` 解析 catalog；
3. 校验 Pack 的必需字段和唯一 `pack_id`；
4. 根据 catalog 信息生成官方 Git 子目录安装源。

新增 Pack 安装服务，负责：

1. 根据 `pack_id` 查找 catalog；
2. 使用当前 `relink-mcp` Python 解释器执行 `python -m pip install`；
3. 安装成功后重新发现目标 Pack 的 entry point；
4. 校验发现的 manifest 与 catalog 的 `pack_id`、包名和版本一致；
5. 通过现有 `PackInstallationRepository.save_installation()` 保存 `enabled=True`；
6. 通过 `PluginHost` 将目标 Pack 注册到当前 MCP Server。

MCP Server 增加两个 Core 工具：

- `pack_list`：返回官方 catalog 中的 Pack、版本、描述和当前安装/启用状态；
- `pack_install`：接受 catalog 中的 `pack_id`，安装、校验、持久化并热注册该 Pack。

## 官方 Catalog

`relink-plugins/catalog.toml` 是官方 Pack 的唯一目录来源，初始结构如下：

```toml
[repository]
url = "https://github.com/poleHansen/relink-plugins.git"
revision = "main"

[[packs]]
pack_id = "ideas"
name = "Idea Pack"
package_name = "relink-pack-ideas"
version = "0.1.0"
description = "Official Relink Idea Pack."
subdirectory = "packs/ideas"
```

Core 默认从以下地址读取 catalog：

```text
https://raw.githubusercontent.com/poleHansen/relink-plugins/main/catalog.toml
```

catalog 地址和仓库 revision 使用配置默认值，并允许通过环境变量覆盖，以支持测试和镜像部署。

安装源由仓库 URL、revision 和 `subdirectory` 组成，例如：

```text
git+https://github.com/poleHansen/relink-plugins.git@main#subdirectory=packs/ideas
```

实际生成格式必须符合当前 `pip` 支持的 VCS URL 语法。

## 热加载流程

```text
Hermes 对话
  -> pack_list
  -> 用户选择 pack_id
  -> pack_install(pack_id)
  -> 读取并校验 catalog
  -> 当前 Python 环境安装官方 Pack
  -> 重新发现 entry point
  -> 校验 PackManifest
  -> 保存 pack_installations(enabled=true)
  -> PluginHost 注册该 Pack 的 MCP 工具
  -> 返回成功并提示从下一条消息开始使用
```

`MCPServer.add_tool()` 会更新运行中的 tool manager，因此服务端可以在当前进程中新增工具。SDK 的工具列表变更通知属于连接/session 层，`MCPServer` 没有统一公开的通知接口；实现应在当前请求能取得合法 session context 时发送 `tools/list_changed`，否则保持热注册并在结果中提示客户端可能需要刷新 MCP 连接。

当前对话轮次不假定模型已经获得新工具定义。安装结果应提示用户从下一条消息开始使用；不要求重启整个 MCP Server。

## 状态与错误处理

- catalog 获取失败：返回 catalog 不可用，不执行安装；
- catalog 格式错误或存在重复 `pack_id`：返回 catalog 无效，不执行安装；
- `pack_id` 不存在：返回错误和合法 Pack 标识，不执行安装；
- Pack 已安装且已启用：返回当前状态，不重复安装或注册；
- Python 安装失败：返回安装失败，不新增或覆盖启用记录；
- 安装成功但 entry point 不可发现：返回校验失败，不启用；
- entry point manifest 不匹配：返回校验失败，不启用；
- Pack 工具注册失败：保留安装事实但不写入 `enabled=True`，返回未启用状态；
- 数据库不可用：返回存储失败，不报告安装流程已完成。

安装服务必须先完成安装和 Pack 校验，再保存启用记录。注册失败时不得让数据库状态表示为可用 Pack。

## 测试

### Catalog

- 解析有效 catalog；
- 缺少必需字段时拒绝；
- 重复 `pack_id` 时拒绝；
- 生成官方 Git 子目录安装源。

### 安装服务

- 成功安装、校验并保存启用记录；
- 安装命令失败时不写入启用记录；
- 安装后 entry point 校验失败时不启用；
- 已启用 Pack 不重复安装或注册。

### MCP 与 Plugin Host

- `pack_list` 返回 catalog 和当前安装状态；
- `pack_install` 成功后动态注册 Pack 工具；
- 未知 Pack 不执行安装；
- 连接 context 可用时发送工具列表变更通知，context 不可用时仍完成热注册并返回刷新提示。

测试使用注入的 catalog loader、安装命令执行器、Pack Registry 和安装仓库，避免测试依赖网络或真实 Python 环境安装。

## 影响范围

- 新增 `relink.plugins.catalog`；
- 新增 Pack 安装服务模块；
- 扩展 `PluginHost` 支持按 Pack 热注册；
- 在 `mcp_server.py` 增加 `pack_list` 和 `pack_install`；
- 在 `relink-plugins` 增加 `catalog.toml`；
- 更新 README 和运维说明；
- 不修改数据库 schema、Cognitive Kernel 或现有 Pack 协议。

