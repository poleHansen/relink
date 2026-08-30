from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
import logging
import os
from typing import Any, Literal, TypedDict
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from mcp.server.mcpserver import MCPServer
from pydantic import ValidationError
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

from relink.kernel.models import (
    ObjectRecord,
    SourceDraft,
    SourceRecord,
    TaskRecord,
)
from relink.kernel.services import CognitiveKernel
from relink.plugins.registry import PackLoadError
from relink.runtime import create_cognitive_kernel, create_plugin_host
from relink.storage.db import create_engine
from relink.settings import DEFAULT_RELINK_TIMEZONE, Settings


logger = logging.getLogger(__name__)


class HealthStatus(TypedDict):
    status: str
    service: str


class CurrentTimeResult(TypedDict):
    iso: str
    date: str
    time: str
    timezone: str
    utc_offset: str


class CognitiveResult(TypedDict):
    status: str
    object_ids: list[str]
    summary: str
    sources: list[dict[str, Any]]
    next_actions: list[str]


server = MCPServer(
    name="relink-cognitive",
    version="0.1.0",
    description="Relink personal cognitive infrastructure.",
)

_engine: Engine | None = None
_engine_url: str | None = None
_kernel: CognitiveKernel | None = None
_kernel_url: tuple[str, str | None, str | None] | None = None
_plugins_registered = False
_plugin_errors: list[PackLoadError] = []


def health_status() -> HealthStatus:
    return {
        "status": "ok",
        "service": "relink-cognitive",
    }


def _configured_timezone_name() -> str:
    return os.environ.get("RELINK_TIMEZONE") or DEFAULT_RELINK_TIMEZONE


def _format_utc_offset(local_time: datetime) -> str:
    offset = local_time.utcoffset()
    if offset is None:
        return "+00:00"
    total_minutes = int(offset.total_seconds() // 60)
    sign = "+" if total_minutes >= 0 else "-"
    absolute_minutes = abs(total_minutes)
    hours, minutes = divmod(absolute_minutes, 60)
    return f"{sign}{hours:02d}:{minutes:02d}"


@server.tool(
    name="service_health_check",
    description="Check that the Relink Cognitive MCP Server is available.",
    structured_output=True,
)
def service_health_check() -> HealthStatus:
    return health_status()


@server.tool(
    name="current_time",
    description="Return the current exact time in Relink's configured timezone.",
    structured_output=True,
)
def current_time() -> CurrentTimeResult:
    timezone_name = _configured_timezone_name()
    try:
        timezone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise RuntimeError(f"Invalid RELINK_TIMEZONE: {timezone_name}") from exc

    local_time = datetime.now(timezone).replace(microsecond=0)
    return {
        "iso": local_time.isoformat(),
        "date": local_time.date().isoformat(),
        "time": local_time.time().isoformat(),
        "timezone": timezone_name,
        "utc_offset": _format_utc_offset(local_time),
    }


def _storage_engine() -> Engine:
    global _engine, _engine_url

    try:
        database_url = Settings().database_url
    except ValidationError as exc:
        raise RuntimeError("Relink configuration is incomplete") from exc
    if _engine is None or _engine_url != database_url:
        _engine = create_engine(database_url)
        _engine_url = database_url
    return _engine


def _cognitive_kernel() -> CognitiveKernel:
    global _kernel, _kernel_url

    try:
        settings = Settings()
    except ValidationError as exc:
        raise RuntimeError("Relink configuration is incomplete") from exc
    database_url = settings.database_url
    config = settings.embedding_config
    cache_key = (
        database_url,
        None if config is None else config.base_url,
        None if config is None else config.model,
    )
    engine = _storage_engine()
    if _kernel is None or _kernel_url != cache_key:
        _kernel = create_cognitive_kernel(
            engine=engine,
            embedding_config=config,
        )
        _kernel_url = cache_key
    return _kernel


def register_installed_pack_tools() -> None:
    global _plugins_registered, _plugin_errors

    if _plugins_registered:
        return
    try:
        engine = _storage_engine()
        host = create_plugin_host(
            engine=engine,
            kernel=_cognitive_kernel(),
        )
        host.register_enabled_pack_tools(server)
        _plugin_errors = list(host.errors)
    except Exception as exc:  # noqa: BLE001
        _plugin_errors = [
            PackLoadError(
                entry_point="plugin_host",
                message=f"failed to initialize Plugin Host: {exc}",
            )
        ]
    for error in _plugin_errors:
        logger.warning("%s", error.message)
    _plugins_registered = True


def _error_result(summary: str) -> CognitiveResult:
    return {
        "status": "error",
        "object_ids": [],
        "summary": summary,
        "sources": [],
        "next_actions": [],
    }


def _source_reference(
    source: SourceRecord | SourceDraft,
    object_id: str,
) -> dict[str, Any]:
    return {
        "id": source.id,
        "object_id": object_id,
        "source_type": source.source_type,
        "external_id": source.external_id,
        "uri": source.uri,
    }


def _object_summary(object_row: ObjectRecord) -> str:
    return f"[{object_row.kind}] {object_row.content}"


def _result_from_objects(objects: Sequence[ObjectRecord]) -> CognitiveResult:
    return {
        "status": "ok",
        "object_ids": [object_row.id for object_row in objects],
        "summary": "\n".join(
            _object_summary(object_row) for object_row in objects
        ),
        "sources": [
            _source_reference(object_row.source, object_row.id)
            for object_row in objects
        ],
        "next_actions": [],
    }


@server.tool(
    name="cognitive_capture",
    description="Save an original message as a source-linked cognitive object.",
    structured_output=True,
)
def cognitive_capture(
    subject_id: str,
    content: str,
    kind: str = "note",
    namespace: str = "personal",
    source_type: str = "message",
    external_id: str | None = None,
    uri: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> CognitiveResult:
    try:
        captured = _cognitive_kernel().capture(
            subject_id=subject_id,
            content=content,
            kind=kind,
            namespace=namespace,
            source_type=source_type,
            external_id=external_id,
            uri=uri,
            metadata=metadata,
        )
        return {
            "status": "ok",
            "object_ids": [captured.object.id],
            "summary": captured.object.content,
            "sources": [
                _source_reference(captured.source, captured.object.id)
            ],
            "next_actions": [],
        }
    except ValueError as exc:
        return _error_result(str(exc))
    except (RuntimeError, SQLAlchemyError):
        return _error_result("无法保存认知对象，请检查数据库配置和连接状态。")


@server.tool(
    name="cognitive_search",
    description="Search stored cognitive objects by keyword and return their sources.",
    structured_output=True,
)
def cognitive_search(
    subject_id: str,
    query: str = "",
    namespace: str | None = None,
    limit: int = 10,
) -> CognitiveResult:
    limit = max(1, min(limit, 50))
    try:
        results = _cognitive_kernel().search(
            subject_id=subject_id,
            query=query,
            namespace=namespace,
            limit=limit,
        )
        return _result_from_objects([result.object for result in results])
    except (RuntimeError, SQLAlchemyError):
        return _error_result("无法搜索认知对象，请检查数据库配置和连接状态。")


@server.tool(
    name="cognitive_related",
    description="Find objects directly related to a stored cognitive object.",
    structured_output=True,
)
def cognitive_related(
    subject_id: str,
    object_id: str,
    limit: int = 10,
) -> CognitiveResult:
    limit = max(1, min(limit, 50))
    try:
        related = _cognitive_kernel().related(
            subject_id=subject_id,
            object_id=object_id,
            limit=limit,
        )
        if not related:
            return _error_result("没有找到相关对象。")
        return _result_from_objects([object_row for _, object_row in related])
    except (RuntimeError, SQLAlchemyError):
        return _error_result("无法读取相关对象，请检查数据库配置和连接状态。")


@server.tool(
    name="cognitive_get",
    description="Read one stored cognitive object and its original source.",
    structured_output=True,
)
def cognitive_get(subject_id: str, object_id: str) -> CognitiveResult:
    try:
        object_row = _cognitive_kernel().get(
            subject_id=subject_id,
            object_id=object_id,
        )
        if object_row is None:
            return _error_result("没有找到指定的认知对象。")
        return _result_from_objects([object_row])
    except (RuntimeError, SQLAlchemyError):
        return _error_result("无法读取认知对象，请检查数据库配置和连接状态。")


def _task_summary(task: TaskRecord) -> str:
    parts = [f"[task] {task.title}", f"status={task.status}"]
    if task.goal_id is not None:
        parts.append(f"goal_id={task.goal_id}")
    if task.due_at is not None:
        parts.append(f"due_at={task.due_at.isoformat()}")
    return " ".join(parts)


def _task_result(tasks: Sequence[TaskRecord]) -> CognitiveResult:
    return {
        "status": "ok",
        "object_ids": [task.id for task in tasks],
        "summary": "\n".join(_task_summary(task) for task in tasks),
        "sources": [],
        "next_actions": [],
    }


def _task_error(summary: str) -> CognitiveResult:
    return _error_result(summary)


@server.tool(
    name="task_create",
    description="Create a reusable task, optionally linked to a Goal.",
    structured_output=True,
)
def task_create(
    subject_id: str,
    title: str,
    goal_id: str | None = None,
    description: str | None = None,
    status: Literal["pending", "in_progress", "completed", "cancelled"] = "pending",
    due_at: datetime | None = None,
    metadata: dict[str, Any] | None = None,
) -> CognitiveResult:
    try:
        task = _cognitive_kernel().create_task(
            subject_id=subject_id,
            title=title,
            goal_id=goal_id,
            description=description,
            status=status,
            due_at=due_at,
            metadata=metadata,
        )
        return _task_result([task])
    except ValueError as exc:
        return _task_error(str(exc))
    except (RuntimeError, SQLAlchemyError):
        return _task_error("无法创建任务，请检查数据库配置和连接状态。")


@server.tool(
    name="task_list",
    description="List tasks for a subject, optionally filtered by Goal or status.",
    structured_output=True,
)
def task_list(
    subject_id: str,
    goal_id: str | None = None,
    status: Literal["pending", "in_progress", "completed", "cancelled"] | None = None,
    limit: int = 50,
) -> CognitiveResult:
    try:
        tasks = _cognitive_kernel().list_tasks(
            subject_id=subject_id,
            goal_id=goal_id,
            status=status,
            limit=limit,
        )
        if not tasks:
            return _task_error("没有找到任务。")
        return _task_result(tasks)
    except ValueError as exc:
        return _task_error(str(exc))
    except (RuntimeError, SQLAlchemyError):
        return _task_error("无法读取任务，请检查数据库配置和连接状态。")


@server.tool(
    name="task_update",
    description="Update a task title, description, status, or due time.",
    structured_output=True,
)
def task_update(
    subject_id: str,
    task_id: str,
    status: Literal["pending", "in_progress", "completed", "cancelled"] | None = None,
    title: str | None = None,
    description: str | None = None,
    due_at: datetime | None = None,
) -> CognitiveResult:
    try:
        task = _cognitive_kernel().update_task(
            subject_id=subject_id,
            task_id=task_id,
            status=status,
            title=title,
            description=description,
            due_at=due_at,
        )
        return _task_result([task])
    except ValueError as exc:
        return _task_error(str(exc))
    except (RuntimeError, SQLAlchemyError):
        return _task_error("无法更新任务，请检查数据库配置和连接状态。")


def main() -> None:
    register_installed_pack_tools()
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
