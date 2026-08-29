# OpenAI-Compatible Embeddings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a real optional OpenAI-compatible embedding path for capture, semantic retrieval, and one-shot backfill while retaining keyword-only operation without embedding configuration.

**Architecture:** The Cognitive Kernel owns the embedding port and blends keyword, semantic, and related candidates. An Integration Adapter performs the OpenAI-compatible HTTP request, and the SQLAlchemy Storage adapter persists and queries vectors filtered by their model identifier. The MCP adapter only wires configured dependencies; Domain Packs continue to depend only on the Kernel.

**Tech Stack:** Python standard library `urllib`, Pydantic Settings, PostgreSQL with pgvector, `pgvector==0.5.0`, SQLAlchemy 2.x, Alembic, pytest.

---

### Task 1: Add Optional Settings and OpenAI-Compatible Provider

**Files:**
- Create: `src/relink/integrations/__init__.py`
- Create: `src/relink/integrations/openai_embeddings.py`
- Modify: `src/relink/settings.py`
- Modify: `tests/test_settings.py`
- Create: `tests/unit/integrations/test_openai_embeddings.py`

- [x] **Step 1: Write the failing settings tests**

```python
def test_settings_allows_keyword_only_operation(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://relink:password@localhost/relink")
    monkeypatch.delenv("EMBEDDING_BASE_URL", raising=False)
    monkeypatch.delenv("EMBEDDING_API_KEY", raising=False)
    monkeypatch.delenv("EMBEDDING_MODEL", raising=False)

    assert Settings(_env_file=None).embedding_config is None


def test_settings_rejects_partial_embedding_configuration(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://relink:password@localhost/relink")
    monkeypatch.setenv("EMBEDDING_MODEL", "text-embedding-3-small")

    with pytest.raises(ValidationError, match="embedding configuration"):
        Settings(_env_file=None)
```

- [x] **Step 2: Run the settings tests and verify they fail**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/test_settings.py -q"
```

Expected: the tests fail because `embedding_config` and group validation do not exist.

- [x] **Step 3: Write the failing provider tests**

```python
def test_provider_posts_openai_compatible_embedding_request():
    opener = RecordingOpener({"data": [{"embedding": [0.25, -0.5]}]})
    provider = OpenAICompatibleEmbeddingProvider(
        base_url="https://embedding.example/v1",
        api_key="test-key",
        model="test-model",
        opener=opener,
    )

    assert provider.embed("hello") == [0.25, -0.5]
    assert opener.request.full_url == "https://embedding.example/v1/embeddings"
    assert opener.request.get_header("Authorization") == "Bearer test-key"
    assert json.loads(opener.request.data) == {"model": "test-model", "input": "hello"}


def test_provider_rejects_invalid_embedding_response():
    provider = OpenAICompatibleEmbeddingProvider(...)

    with pytest.raises(EmbeddingProviderError):
        provider.embed("hello")
```

- [x] **Step 4: Run the provider tests and verify they fail**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/unit/integrations/test_openai_embeddings.py -q"
```

Expected: import failure because the Integration Adapter does not exist.

- [x] **Step 5: Implement the minimal configuration and provider**

Add an immutable `EmbeddingConfig` with `base_url`, `api_key`, and `model`.
Make `Settings.embedding_config` return it only for a complete configuration.
Use a Pydantic model validator to reject any partial group.

Implement this provider shape:

```python
class OpenAICompatibleEmbeddingProvider:
    def __init__(self, *, base_url: str, api_key: str, model: str, opener=urlopen):
        ...

    def embed(self, text: str) -> list[float]:
        request = Request(
            self._endpoint,
            data=json.dumps({"model": self.model, "input": text}).encode(),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        ...
```

Raise `EmbeddingProviderError` for empty input, network/HTTP failures, malformed JSON, empty vectors, booleans, and non-finite values. Do not include the key or input content in exception messages.

- [x] **Step 6: Run provider and settings tests**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/test_settings.py tests/unit/integrations/test_openai_embeddings.py -q"
```

Expected: all tests pass.

### Task 2: Add Kernel Embedding Ports and Retrieval Fallback

**Files:**
- Modify: `src/relink/kernel/ports.py`
- Modify: `src/relink/kernel/services.py`
- Modify: `src/relink/kernel/retrieval.py`
- Modify: `tests/unit/kernel/test_retrieval.py`
- Create: `tests/unit/kernel/test_embeddings.py`

- [x] **Step 1: Write failing Kernel tests**

```python
def test_capture_persists_embedding_after_source_linked_object():
    repository = RecordingRepository()
    kernel = CognitiveKernel(objects=repository, embeddings=StaticEmbeddings())

    captured = kernel.capture(...)

    assert repository.saved_captures == [captured]
    assert repository.saved_embeddings == [("default", captured.object.id, "test-model", [0.1, 0.2])]


def test_search_merges_semantic_results_when_provider_is_available():
    kernel = CognitiveKernel(search=SearchRepository(), embeddings=StaticEmbeddings())

    results = kernel.search(subject_id="default", query="assistant", limit=10)

    assert [(item.object.id, item.reason) for item in results] == [
        ("keyword-and-semantic", "keyword+semantic"),
        ("semantic-only", "semantic"),
    ]


def test_search_falls_back_to_keyword_when_embedding_provider_fails():
    kernel = CognitiveKernel(search=SearchRepository(), embeddings=FailingEmbeddings())

    assert [item.reason for item in kernel.search(subject_id="default", query="assistant")] == ["keyword"]
```

- [x] **Step 2: Run the focused Kernel tests and verify they fail**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/unit/kernel/test_embeddings.py tests/unit/kernel/test_retrieval.py -q"
```

Expected: failures because the Kernel has no embedding port and semantic retrieval is absent.

- [x] **Step 3: Extend Kernel ports and retrieval**

Add these explicit protocols:

```python
class EmbeddingProvider(Protocol):
    model: str

    def embed(self, text: str) -> Sequence[float]: ...


class EmbeddingRepository(Protocol):
    def save_embedding(self, *, subject_id: str, object_id: str, model: str, embedding: Sequence[float]) -> None: ...


class SearchProvider(Protocol):
    def semantic(self, *, subject_id: str, embedding: Sequence[float], model: str, namespace: str | None, kind: str | None, status: str | None, limit: int) -> Sequence[SearchCandidate]: ...
```

`CognitiveKernel.capture` must call `persist_capture` first and then try the embedding write. Catch only the defined embedding/provider errors for this enrichment path and log diagnostics without content or key.

`CognitiveKernel.search` must always call keyword retrieval. When an embedding provider exists, request one query vector and merge semantic candidates; on defined provider/storage errors, return the keyword candidates unchanged. Update `merge_candidates` so it retains the ordered reasons `keyword`, `semantic`, and `related`, with weights `1.0`, `0.8`, and `0.4`.

- [x] **Step 4: Run focused Kernel tests**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/unit/kernel -q"
```

Expected: all Kernel tests pass.

### Task 3: Restore pgvector Storage and Migration

**Files:**
- Modify: `src/relink/storage/models.py`
- Modify: `src/relink/storage/repositories.py`
- Create: `migrations/versions/0003_add_embedding_support.py`
- Modify: `pyproject.toml`
- Modify: `uv.lock`
- Modify: `docker-compose.yml`
- Modify: `tests/test_storage.py`

- [x] **Step 1: Write failing storage tests**

```python
def test_initial_schema_supports_embedding_model_and_vector():
    ...
    assert {"embedding", "embedding_model"}.issubset(object_columns)
    assert connection.execute(text("select extname from pg_extension where extname = 'vector'")).scalar_one() == "vector"


def test_semantic_search_filters_by_embedding_model():
    repository = SqlAlchemyKernelRepository(engine)
    ...
    repository.save_embedding(subject_id=subject_id, object_id=first_id, model="model-a", embedding=[1, 0])
    repository.save_embedding(subject_id=subject_id, object_id=second_id, model="model-b", embedding=[1, 0])

    results = repository.semantic(subject_id=subject_id, embedding=[1, 0], model="model-a", namespace=None, kind=None, status=None, limit=10)

    assert [result.object.id for result in results] == [first_id]
```

- [x] **Step 2: Run the storage tests and verify they fail**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/python -m pytest tests/test_storage.py -q"
```

Expected: failures because the schema and repository lack vectors.

- [x] **Step 3: Restore explicit pgvector support**

Add `pgvector==0.5.0` to `pyproject.toml` and regenerate `uv.lock` with `uv lock` when `uv` is available.

Use the current SQLAlchemy API:

```python
from pgvector.sqlalchemy import VECTOR

embedding: Mapped[list[float] | None] = mapped_column(VECTOR)
embedding_model: Mapped[str | None] = mapped_column(String(256))
```

In the storage repository, write vectors with a subject/object guard and query with:

```python
distance = CognitiveObject.embedding.cosine_distance(list(embedding)).label("distance")
statement = statement.where(
    CognitiveObject.embedding.is_not(None),
    CognitiveObject.embedding_model == model,
).order_by(distance)
```

Return `1 - float(distance)` as the semantic score. Do not add an approximate vector index because an unconstrained vector column supports compatible providers with different dimensions and the current data size does not justify more index complexity.

Create `0003_add_embedding_support.py` with `CREATE EXTENSION IF NOT EXISTS vector`, nullable `embedding vector` and `embedding_model varchar(256)` fields, and an index on `embedding_model`. Its downgrade removes the two fields but leaves the extension installed.

Restore the pgvector PostgreSQL image in Docker Compose.

- [x] **Step 4: Apply migration and run storage tests**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/alembic upgrade head"
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/python -m pytest tests/test_storage.py -q"
```

Expected: migration succeeds and all storage tests pass.

### Task 4: Wire MCP and Implement Bounded Backfill CLI

**Files:**
- Modify: `src/relink/mcp_server.py`
- Modify: `src/relink/cli.py`
- Modify: `tests/test_cli.py`
- Modify: `tests/test_mcp_capture.py`
- Create: `tests/unit/kernel/test_embedding_backfill.py`

- [x] **Step 1: Write failing backfill and MCP wiring tests**

```python
def test_kernel_backfill_skips_objects_already_using_current_model():
    repository = BackfillRepository([missing, current_model, old_model])
    result = CognitiveKernel(objects=repository, embeddings=StaticEmbeddings()).backfill_embeddings()

    assert result.attempted == 2
    assert result.updated == 2
    assert repository.saved_ids == [missing.id, old_model.id]


def test_cli_backfill_requires_embedding_configuration(monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://relink:password@localhost/relink")

    assert main(["embeddings", "backfill"]) == 1
    assert "embedding configuration" in capsys.readouterr().out
```

- [x] **Step 2: Run the tests and verify they fail**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest tests/unit/kernel/test_embedding_backfill.py tests/test_cli.py -q"
```

Expected: failures because neither Kernel nor CLI exposes backfill.

- [x] **Step 3: Implement configuration-aware wiring and bounded backfill**

Make `_cognitive_kernel()` build `OpenAICompatibleEmbeddingProvider` only when `Settings.embedding_config` exists. Include the embedding base URL and model, but never the key, in its cache identity.

Add a `CognitiveKernel.backfill_embeddings(batch_size: int = 100)` method. It reads objects ordered by ID after a cursor, processes every object that has no vector for the active model, continues after per-object provider failures, and returns attempted/updated/failed counts.

Add this CLI command:

```text
relink embeddings backfill [--batch-size 100]
```

It constructs the same repository/provider graph as MCP, prints the three counts, exits `0` when no item fails, and exits `1` for missing configuration or any failed embedding.

- [x] **Step 4: Run CLI, MCP, and backfill tests**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/python -m pytest tests/test_cli.py tests/test_mcp_capture.py tests/unit/kernel/test_embedding_backfill.py -q"
```

Expected: all tests pass with no real embedding key; MCP remains keyword-only without configuration.

### Task 5: Synchronize Documentation and Verify Both Modes

**Files:**
- Modify: `.env.example`
- Modify: `README.md`
- Modify: `docs/operations/hermes-mcp.md`
- Modify: `AGENTS.md`
- Modify: `docs/architecture.md`
- Modify: `docs/superpowers/plans/2026-08-25-relink-cognitive-infrastructure.md`
- Modify: `src/relink.egg-info/PKG-INFO`
- Modify: `src/relink.egg-info/requires.txt`
- Modify: `src/relink.egg-info/SOURCES.txt`

- [x] **Step 1: Document the complete and empty configuration modes**

Add only blank placeholders to `.env.example`:

```env
EMBEDDING_BASE_URL=
EMBEDDING_API_KEY=
EMBEDDING_MODEL=
```

Document that all three are required to enable semantic retrieval; no embedding configuration means keyword-only retrieval. Include `uv run relink embeddings backfill` after the API settings are added locally. Do not add a key or a default provider URL to repository files.

- [x] **Step 2: Update package metadata**

Regenerate lock and package metadata with `uv lock` and `uv sync --extra dev` when `uv` is installed. If that environment is unavailable, update the checked-in metadata so it contains `pgvector==0.5.0` and the new source files; do not claim that the current stale virtual environment has been rebuilt.

- [x] **Step 3: Verify keyword-only mode**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m pytest -q"
```

Expected: complete suite passes, with database tests skipped only when `DATABASE_URL` is absent.

- [x] **Step 4: Verify PostgreSQL mode**

Run:

```powershell
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/alembic upgrade head"
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/python -m pytest -q"
wsl.exe bash -lc "cd /mnt/d/code/relink && DATABASE_URL=<configured-url> .venv/bin/python -m relink.cli db check"
wsl.exe bash -lc "cd /mnt/d/code/relink && .venv/bin/python -m compileall -q src tests migrations"
```

Expected: full suite passes, CLI reports `schema: ok`, and compileall exits zero.
