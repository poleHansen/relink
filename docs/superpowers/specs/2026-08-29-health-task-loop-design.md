# Health Task Loop Design

**Date:** 2026-08-29

## Goal

Complete the reusable task workflow needed by the Health Pack: create tasks from health recommendations, associate them with health goals, inspect them, and update their status.

## Scope

Add generic Task support to the Cognitive Kernel and expose it through MCP:

- `task_create`: create a task for a subject with an optional Goal, description, due time, and metadata.
- `task_list`: list tasks for a subject, optionally filtered by Goal and status.
- `task_update`: update a task title, status, description, or due time.

The supported task statuses are `pending`, `in_progress`, `completed`, and `cancelled`. New tasks default to `pending`.

The Health Pack keeps producing `next_actions` from `health_check`. Hermes explicitly converts each selected recommendation into a `task_create` call with the health `goal_id`. `health_check` does not create tasks automatically, so repeating a health check cannot create duplicates implicitly.

## Architecture

Task is a domain-independent Kernel concept. Add `TaskDraft` and `TaskRecord` to `kernel.models`, a `TaskRepository` port to `kernel.ports`, and task application methods to `CognitiveKernel`. The SQLAlchemy adapter implements the port using the existing `tasks` table; no new table or migration is required.

The MCP adapter validates task input and delegates to the Kernel. It returns the existing structured result shape:

```text
status
object_ids
summary
sources
next_actions
```

Task IDs are returned in `object_ids`. Task summaries include the task title, status, optional Goal ID, and due time. Tasks have no source object, so `sources` remains empty.

## Data Rules

- `subject_id` and `title` are required and must not be blank.
- `goal_id`, when provided, must identify a Goal belonging to the same subject.
- `status` must be one of the four supported values.
- A task update must provide at least one mutable field.
- Title and description are normalized by trimming surrounding whitespace.
- `due_at` is optional and is passed as a timezone-aware datetime when supplied by MCP.
- Task metadata is stored as JSON and copied rather than shared between layers.

## Health Flow

The supported end-to-end sequence is:

```text
health_check
  -> Hermes selects a next_action
  -> task_create(goal_id=<health goal>)
  -> task_update(status="in_progress" or "completed")
  -> task_list(goal_id=<health goal>)
```

No Action entity, scheduler, reminder delivery, or Hermes Cron integration is added in this slice.

## Error Handling

Kernel validation raises `ValueError` for invalid task input or a missing Goal. MCP tools convert these into the existing user-readable error result. Storage and configuration failures continue to use the existing runtime error result. No raw SQL, credentials, or stack traces are exposed.

## Testing

Add unit tests for Kernel task validation and repository delegation, MCP schema and tool exposure tests, and PostgreSQL integration tests that verify:

- creation persists a task with the requested Goal;
- listing filters by Goal and status;
- updates change task fields and status;
- cross-subject Goal IDs are rejected;
- Health recommendations can be converted into a Goal-linked task through the MCP-facing workflow.

Run the complete PostgreSQL-backed test suite after implementation.

## Out of Scope

- Automatic task creation inside `health_check`.
- Action creation, reminders, scheduling, or Cron.
- Task dependencies, recurrence, priorities, assignees, or subtasks.
- Paper tasks or Idea-specific task rules.
- A new UI or HTTP API.
