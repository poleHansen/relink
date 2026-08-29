# Health Task Loop Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add reusable task creation, listing, and status updates so Hermes can turn Health recommendations into Goal-linked tasks.

**Architecture:** Task is a domain-independent Cognitive Kernel capability. Add Task draft/record types and a repository port, implement them in the existing SQLAlchemy adapter using the existing `tasks` table, and expose the operations through the MCP adapter. Health analysis continues to return recommendations; Hermes explicitly calls `task_create` and then `task_update` or `task_list`.

**Tech Stack:** Python 3.11, pytest, Pydantic, SQLAlchemy, PostgreSQL, MCP SDK.

---

### Task 1: Add Kernel task contracts and unit tests

**Files:**
- Modify: `src/relink/kernel/models.py`
- Modify: `src/relink/kernel/ports.py`
- Modify: `src/relink/kernel/services.py`
- Create: `tests/unit/kernel/test_tasks.py`

- [x] **Step 1: Write failing unit tests**

Cover these behaviors with repository fakes:

- `create_task` trims the title, defaults status to `pending`, and delegates the Goal-linked draft to `TaskRepository`.
- `create_task` rejects a missing Goal in the same subject.
- `create_task` rejects a Goal belonging to another subject.
- `update_task` rejects an empty update and delegates mutable fields.
- `list_tasks` clamps the requested limit and delegates Goal/status filters.

- [x] **Step 2: Run the new unit tests and confirm the expected failure**

Run:

```bash
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/unit/kernel/test_tasks.py -q"
```

Expected: collection or attribute failures because Task contracts and Kernel methods do not yet exist.

- [x] **Step 3: Add `TaskDraft`, `TaskRecord`, and task status constants**

Define task records with `id`, `subject_id`, optional `goal_id`, `title`, optional `description`, `status`, optional timezone-aware `due_at`, copied metadata, `created_at`, and `updated_at`. Use the statuses `pending`, `in_progress`, `completed`, and `cancelled`; new drafts use `pending`.

- [x] **Step 4: Add the `TaskRepository` port and Kernel methods**

Add repository methods for saving, listing, and updating tasks. Add `CognitiveKernel.create_task`, `CognitiveKernel.list_tasks`, and `CognitiveKernel.update_task`. Validate required text, status, mutable update fields, and same-subject Goal ownership through the existing Goal repository.

- [x] **Step 5: Run the unit tests and confirm they pass**

Run the focused command from Step 2. Expected: all new Kernel task tests pass.

### Task 2: Implement SQLAlchemy Task persistence and integration tests

**Files:**
- Modify: `src/relink/storage/repositories.py`
- Modify: `src/relink/storage/__init__.py`
- Create: `tests/test_tasks.py`

- [x] **Step 1: Write failing PostgreSQL integration tests**

Verify that a Goal-linked task is persisted, listing filters by Goal and status, updates change title/description/status/due time, and a cross-subject Goal cannot be linked. Clean up test subjects, Goals, and Tasks in `finally` blocks.

- [x] **Step 2: Run the focused integration tests and confirm the expected failure**

Run:

```bash
wsl.exe bash -lc "cd /mnt/d/code/relink && tr -d '\\r' < .env > /tmp/relink.env && set -a && . /tmp/relink.env && set +a && .venv/bin/python -m pytest tests/test_tasks.py -q"
```

Expected: failures because the SQLAlchemy repository does not implement the Task port.

- [x] **Step 3: Implement Task repository persistence**

Use the existing `tasks` table and repository transaction/session helpers. Save and reload records, order lists by `created_at` descending, apply optional Goal/status filters, and update only supplied mutable fields. Keep storage access behind `SqlAlchemyKernelRepository`.

- [x] **Step 4: Run the focused integration tests and confirm they pass**

Run the command from Step 2. Expected: all Task persistence tests pass.

### Task 3: Expose Task operations through MCP

**Files:**
- Modify: `src/relink/mcp_server.py`
- Modify: `tests/test_mcp_health.py`

- [x] **Step 1: Add failing MCP schema and delegation tests**

Assert that the MCP server exposes `task_create`, `task_list`, and `task_update`; the create/update schemas use the four allowed statuses; and the tools return structured task results with task IDs, summaries, empty sources, and readable validation errors.

- [x] **Step 2: Run the focused MCP tests and confirm the expected failure**

Run:

```bash
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/test_mcp_health.py tests/unit/test_mcp_kernel_adapter.py -q"
```

Expected: failure because the three MCP tools are not exposed.

- [x] **Step 3: Add MCP task inputs, result formatting, and tool handlers**

Use `Literal` for task statuses and `datetime | None` for `due_at`. Delegate to `CognitiveKernel`, return task IDs in `object_ids`, and catch `ValueError`/`RuntimeError` using the existing structured error format. Do not add direct SQL or automatic task creation to `health_check`.

- [x] **Step 4: Run the focused MCP tests and confirm they pass**

Run the command from Step 2. Expected: all focused MCP tests pass.

### Task 4: Verify the Health Task loop and documentation

**Files:**
- Modify: `README.md`
- Modify: `docs/operations/hermes-mcp.md`
- Modify: `docs/superpowers/plans/2026-08-25-relink-cognitive-infrastructure.md`

- [x] **Step 1: Document the new MCP tools and explicit Health flow**

Add `task_create`, `task_list`, and `task_update` to the tool list and document the sequence `health_check -> task_create(goal_id) -> task_update/task_list`. State that `health_check` does not create tasks automatically.

- [x] **Step 2: Run the complete configured PostgreSQL test suite**

Run:

```bash
wsl.exe bash -lc "cd /mnt/d/code/relink && tr -d '\\r' < .env > /tmp/relink.env && set -a && . /tmp/relink.env && set +a && .venv/bin/alembic current && .venv/bin/python -m pytest -q -rs"
```

Result: migration `0003_add_embedding_support (head)` and the complete configured PostgreSQL suite passed with `73 passed`.

- [x] **Step 3: Check the final diff without committing**

Run:

```bash
git diff --check
git status --short
```

Result: `git diff --check` reported no whitespace errors. The user will review and commit the changes manually.
