# Idea Feasibility Context Design

**Date:** 2026-08-29

## Goal

Complete the Idea Pack feasibility workflow by including explicitly related internal idea objects in the persisted analysis context.

## Scope

When `idea_feasibility` is called, Relink will:

1. Load the requested idea.
2. Read its existing relations through `CognitiveKernel.related()`.
3. Keep only related objects from the Idea Pack and remove duplicates.
4. Persist the analysis with the requested idea plus those related idea IDs in `subject_object_ids`.
5. Preserve the current behavior for supplied external evidence, evidence relations, next actions, and MCP output.

Hermes remains responsible for external web search and for generating the supplied answer. Relink only stores the answer and supplied evidence with source references.

## Architecture

The change stays inside `domains/ideas/workflows.py`. It uses the existing `CognitiveKernel.related()` port and does not access SQLAlchemy or storage tables directly. The MCP adapter and public tool arguments remain unchanged.

The persisted analysis will contain:

```text
subject_object_ids = [idea_id, related_idea_id, ...]
evidence_object_ids = [captured_evidence_id, ...]
model_metadata["related_object_ids"] = [related_idea_id, ...]
```

The original idea is always first. Related IDs are ordered as returned by the kernel, deduplicated, and exclude the original idea. If there are no related ideas, the workflow keeps the current single-subject behavior.

## Error Handling

An existing relation pointing to a missing object is ignored by the kernel repository, so only returned objects can enter the analysis. A storage or kernel runtime error continues to propagate to the existing tool-level user-readable error handling. No fallback search or duplicate relation creation is added.

## Testing

Add workflow coverage that verifies:

- related idea objects are included in the analysis subject IDs;
- duplicate relations do not duplicate subject IDs;
- the original idea is not repeated;
- evidence, evidence relations, and next actions remain intact;
- an idea with no related objects still produces a valid analysis for itself.

Run the focused Idea tests first, then the complete test suite with the configured PostgreSQL database.

## Out of Scope

- Calling Hermes or an external search provider from Relink.
- Automatic semantic or keyword discovery unrelated to explicit relations.
- New database tables or MCP parameters.
- Task/action creation for next actions.
- Paper Pack, Cron, automatic context injection, or production deployment.
