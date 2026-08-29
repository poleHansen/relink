# Idea Feasibility Context Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Include explicitly related Idea Pack objects in persisted idea feasibility analyses.

**Architecture:** Extend the existing Idea Pack workflow to read relations through `CognitiveKernel.related()`. The workflow filters and deduplicates related ideas, then passes them to the existing Kernel analysis persistence API. MCP arguments, storage schema, and Hermes responsibilities remain unchanged.

**Tech Stack:** Python 3.11, pytest, SQLAlchemy, PostgreSQL, existing Relink Cognitive Kernel.

---

### Task 1: Add the failing integration test

**Files:**
- Modify: `tests/test_idea_flow.py`

- [x] **Step 1: Add a test for related analysis subjects**

Add a PostgreSQL-backed test that captures two explicitly related ideas, runs feasibility analysis on the second idea, and asserts that the persisted analysis contains the second idea first and the related first idea second. Also assert that `model_metadata["related_object_ids"]` records the related ID.

- [x] **Step 2: Run the focused test and verify it fails**

Run:

```bash
wsl.exe bash -lc "cd /mnt/d/code/relink && tr -d '\\r' < .env > /tmp/relink.env && set -a && . /tmp/relink.env && set +a && .venv/bin/python -m pytest tests/test_idea_flow.py -q"
```

Expected: the existing Idea tests pass except the new test, which fails because `subject_object_ids` currently contains only `idea_id` and `related_object_ids` is absent.

### Task 2: Implement related Idea context

**Files:**
- Modify: `src/relink/domains/ideas/workflows.py`

- [x] **Step 1: Read explicit relations through the Kernel**

Immediately after validating the requested idea, call:

```python
related_objects = kernel.related(
    subject_id=subject_id,
    object_id=idea_id,
    limit=10,
)
```

Build an ordered, deduplicated list of object IDs from returned objects whose `kind == "idea"` and whose ID is not `idea_id`.

- [x] **Step 2: Persist the expanded subject context**

Set `metadata["related_object_ids"]` to the related ID list and pass `[idea_id, *related_object_ids]` to `kernel.analyze()`. Leave evidence capture, evidence relations, answer, and next actions unchanged.

- [x] **Step 3: Run the focused tests and verify they pass**

Run the same focused command from Task 1. Expected: all Idea tests pass.

### Task 3: Verify the complete change

**Files:**
- Verify: `tests/test_idea_flow.py`
- Verify: `src/relink/domains/ideas/workflows.py`

- [x] **Step 1: Run the full configured PostgreSQL test suite**

Run:

```bash
wsl.exe bash -lc "cd /mnt/d/code/relink && tr -d '\\r' < .env > /tmp/relink.env && set -a && . /tmp/relink.env && set +a && .venv/bin/python -m pytest -q -rs"
```

Expected: 62 passed, 0 failed, 0 skipped.

- [x] **Step 2: Check the final diff**

Run:

```bash
git diff --check
git status --short
```

Expected: no whitespace errors; only the intended test, workflow, and plan files are changed.

- [x] **Step 3: Commit the implementation**

```bash
git add tests/test_idea_flow.py src/relink/domains/ideas/workflows.py docs/superpowers/plans/2026-08-29-idea-feasibility-context.md
git commit -m "feat: include related ideas in feasibility context"
```
