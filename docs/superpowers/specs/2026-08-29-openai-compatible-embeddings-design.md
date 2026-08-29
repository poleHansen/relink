# OpenAI-Compatible Embeddings Design

## Goal

Restore semantic retrieval as a real, optional capability. Relink must use an
OpenAI-compatible embedding endpoint when it is fully configured and must
continue to provide PostgreSQL full-text keyword retrieval when it is not.

## Configuration

Relink reads these optional environment variables:

```text
EMBEDDING_BASE_URL
EMBEDDING_API_KEY
EMBEDDING_MODEL
```

All three variables are an all-or-nothing configuration group:

- When all are empty or absent, no embedding provider is created.
- When all are present, Relink uses the configured endpoint and model.
- When only part of the group is present, startup fails with a configuration
  error that identifies the incomplete embedding configuration.

The repository only contains empty example values. The API key is read from a
local `.env` file or an MCP process environment, never committed, returned by a
tool, or logged.

## Provider Boundary

The Cognitive Kernel owns the `EmbeddingProvider` port. The only initial
adapter is `OpenAICompatibleEmbeddingProvider`, which sends a synchronous JSON
request to:

```text
POST <EMBEDDING_BASE_URL>/embeddings
Authorization: Bearer <EMBEDDING_API_KEY>
{
  "model": "<EMBEDDING_MODEL>",
  "input": "<text>"
}
```

The adapter validates that the response contains a non-empty numeric vector in
`data[0].embedding`. It uses the Python standard library HTTP client so the
project does not need an OpenAI SDK or an additional HTTP dependency.

The MCP adapter constructs this provider only when the settings group is fully
configured. Domain Packs never call the provider or storage directly; they
continue to use `CognitiveKernel`.

## Persistence

PostgreSQL uses the `pgvector` extension and stores two fields on `objects`:

- `embedding`: the vector returned by the provider.
- `embedding_model`: the model identifier used to create that vector.

The vector column has no fixed dimension because compatible providers can use
different models. Every semantic query filters by `embedding_model`, so vectors
from different models cannot be compared accidentally.

A new migration restores the extension and both fields for existing databases.
Fresh databases reach the same state after the historical migrations. Docker
uses the PostgreSQL image that includes pgvector, and `pgvector` is restored as
an explicit Python dependency for SQLAlchemy integration.

## Runtime Flow

### Capture

1. `CognitiveKernel.capture` persists the raw source and cognitive object.
2. If an embedding provider exists, the Kernel requests an embedding for the
   captured content.
3. The storage adapter writes the vector and current model identifier to the
   same object.
4. If the provider request or vector write fails, the capture remains
   successful because the source is already preserved. The failure is emitted
   only to server-side diagnostics; no key or request body is logged.

### Search

1. `CognitiveKernel.search` always runs keyword retrieval.
2. When a provider is configured, it embeds the query and asks storage for
   nearest objects with the same `embedding_model`.
3. Keyword and semantic candidates are weighted and merged. Optional relation
   expansion remains a separate, lower-weight input.
4. If query embedding or semantic storage lookup fails, the search returns the
   keyword result instead of failing the MCP request.

### Backfill

`relink embeddings backfill` iterates through objects without an embedding for
the configured model, requests vectors, and persists each successful result.
It skips objects already tagged with the configured model; an object tagged
with a different model is replaced with a vector from the configured model.
It requires a complete embedding configuration and does not use a queue.

## Error Semantics

- Absent embedding configuration: keyword-only retrieval, no error.
- Partial embedding configuration: startup configuration error.
- Provider network or response failure: capture/search falls back to its
  preserved data or keyword result; diagnostics receive an error without a
  secret.
- Invalid response vector: treated as a provider failure.
- Backfill without configuration: command exits non-zero and names the missing
  configuration group.

## Tests

The implementation must prove:

1. Settings accept no embedding configuration and reject a partial group.
2. The provider produces the OpenAI-compatible request and validates responses.
3. Capture writes an embedding and model through the Kernel when configured.
4. Semantic search filters vectors by model and merges with keyword results.
5. Provider failures preserve capture and return keyword search results.
6. Backfill processes only objects missing the current model's embedding.
7. Migration and Docker configuration provide the pgvector extension.

## Out of Scope

- A provider-specific SDK.
- Background jobs, queues, retries, or rate limiting.
- Automatic re-embedding when a model changes.
- Embeddings for paper ingestion before the Paper Pack exists.
