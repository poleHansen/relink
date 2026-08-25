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
  --connect-timeout 20
```

注册后验证：

```bash
hermes mcp list
hermes mcp test relink-cognitive
```

当前阶段只启用：

```text
health_check
```

## 运行验证

启动新的 Hermes 会话后执行：

```text
Call the relink-cognitive health_check tool and report its result.
```

预期结果：

```text
relink-cognitive: ok
```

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
  --connect-timeout 20
```
