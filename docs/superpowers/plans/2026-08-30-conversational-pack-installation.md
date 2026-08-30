# Conversational Pack Installation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add Core MCP tools that list official Packs from a remote catalog and install, enable, and hot-load a selected Pack without restarting the MCP process.

**Architecture:** Keep the official Pack catalog in `relink-plugins/catalog.toml`. Core loads and validates that catalog through a small catalog module, installs only catalog-approved Git subdirectories using the current Python interpreter, then uses the existing registry, installation repository, and PluginHost to validate, persist, and register the Pack. MCP-facing code remains an adapter and does not enter the Cognitive Kernel.

**Tech Stack:** Python 3.11 standard library (`tomllib`, `urllib`, `subprocess`, `importlib.metadata`), MCP 2.0.0, existing SQLAlchemy repository and pytest suite.

---

### Task 1: Add catalog model and parser

**Files:**
- Create: `src/relink/plugins/catalog.py`
- Test: `tests/unit/plugins/test_catalog.py`

- [ ] **Step 1: Write failing parser and source-generation tests**

Add tests for valid TOML parsing, duplicate/invalid Pack rejection, and official VCS source generation. Use `parse_catalog()` and `PackCatalog.install_source()` as the public API.

- [ ] **Step 2: Run the focused tests and verify they fail**

Run: `wsl.exe bash -lc "cd /mnt/d/code/relink-all/relink && .venv/bin/python -m pytest tests/unit/plugins/test_catalog.py -q"`

Expected: collection/import failure because `relink.plugins.catalog` does not exist.

- [ ] **Step 3: Implement the minimal catalog module**

Define immutable `PackCatalog` and `PackCatalogDocument` dataclasses, `CatalogError`, `parse_catalog(text)`, and `load_catalog(url, opener=...)`. Parse only the required `[repository]` and `[[packs]]` fields, reject empty values and duplicate IDs, and build `git+<repository-url>@<revision>#subdirectory=<subdirectory>` with URL fragment quoting for the subdirectory.

- [ ] **Step 4: Run focused tests and verify they pass**

Run the same pytest command; expected result is PASS.

### Task 2: Add install service and PackHost single-Pack registration

**Files:**
- Modify: `src/relink/plugins/protocol.py`
- Modify: `src/relink/plugins/host.py`
- Create: `src/relink/plugins/installer.py`
- Test: `tests/unit/plugins/test_installer.py`
- Test: `tests/unit/plugins/test_host.py`

- [ ] **Step 1: Write failing installation and hot-registration tests**

Test that a successful installer invokes the current interpreter, validates the discovered Pack manifest, saves an enabled `PackInstallationRecord`, and registers its tool; test that subprocess failure or manifest mismatch does not enable the Pack; test that Host can register one Pack once and rejects duplicate registration.

- [ ] **Step 2: Run focused tests and verify the expected failures**

Run: `wsl.exe bash -lc "cd /mnt/d/code/relink-all/relink && .venv/bin/python -m pytest tests/unit/plugins/test_installer.py tests/unit/plugins/test_host.py -q"`

Expected: import or missing-method failures for the new installer and single-Pack host API.

- [ ] **Step 3: Implement the minimal installer and Host API**

Add `PackInstaller` with injected catalog, registry, installation repository, command runner, interpreter path, and server/context. Use `[sys.executable, "-m", "pip", "install", source]`; pass no shell, capture output, and raise a domain `PackInstallationError` on nonzero exit. Discover the Pack after install, verify manifest ID/package/version, save only after validation, then call `PluginHost.register_pack_tools()`.

Extend `PackInstallationRepository` with `save_installation()` and a lookup method for all installation records. Add `PluginHost.register_pack_tools(pack_id, server, installation=None)` with an in-process set preventing duplicate registration while preserving existing enabled-pack startup behavior.

- [ ] **Step 4: Run focused tests and verify they pass**

Run the same pytest command; expected result is PASS.

### Task 3: Add MCP catalog and install tools

**Files:**
- Modify: `src/relink/settings.py`
- Modify: `src/relink/runtime.py`
- Modify: `src/relink/mcp_server.py`
- Create: `tests/unit/plugins/test_pack_tools.py`

- [ ] **Step 1: Write failing MCP tool tests**

Test `pack_list` returns catalog metadata with installed/enabled state, `pack_install` rejects unknown IDs without running installation, and successful installation adds the Pack tool to `server.list_tools()` without restarting.

- [ ] **Step 2: Run focused tests and verify they fail for the missing tools**

Run: `wsl.exe bash -lc "cd /mnt/d/code/relink-all/relink && .venv/bin/python -m pytest tests/unit/plugins/test_pack_tools.py -q"`

Expected: import/attribute failures because the MCP tools and runtime wiring do not exist.

- [ ] **Step 3: Implement settings, runtime wiring, and MCP tools**

Add defaults for `RELINK_PACK_CATALOG_URL` and `RELINK_PACK_REPOSITORY_REVISION`. Keep a process-level `PluginHost` and installer alongside existing cached kernel state so startup registration and conversational installation share the same registry/install repository. Return structured results with `status`, `packs` or `pack_id`, `installed`, `enabled`, `summary`, and `restart_required`/`refresh_required` fields. The tool uses an injected/current MCP context only when the SDK exposes a usable session for notification; otherwise hot-register and return `refresh_required=True`.

- [ ] **Step 4: Run focused MCP tests and verify they pass**

Run the same pytest command; expected result is PASS.

### Task 4: Add official catalog and documentation

**Files:**
- Create: `D:\code\relink-all\relink-plugins\catalog.toml`
- Modify: `D:\code\relink-all\relink-plugins\README.md`
- Modify: `D:\code\relink-all\relink\README.md`

- [ ] **Step 1: Add catalog entries for Ideas and Health**

Use the existing package metadata and entry-point IDs from both Pack `pyproject.toml` files.

- [ ] **Step 2: Document conversational listing, installation, and refresh behavior**

Document the two MCP tools, official-only restriction, and that the server hot-loads tools while the client may need a connection refresh or the next message to observe the new definitions.

- [ ] **Step 3: Run catalog parsing against the real catalog**

Run: `wsl.exe bash -lc "cd /mnt/d/code/relink-all/relink && .venv/bin/python -c \"from pathlib import Path; from relink.plugins.catalog import parse_catalog; print(len(parse_catalog(Path('/mnt/d/code/relink-all/relink-plugins/catalog.toml').read_text()).packs))\""`

Expected: `2`.

### Task 5: Full verification and cleanup

**Files:**
- Modify only files required by preceding tasks.

- [ ] **Step 1: Run all tests**

Run: `wsl.exe bash -lc "cd /mnt/d/code/relink-all/relink && .venv/bin/python -m pytest -q"`

Expected: all tests pass with zero failures.

- [ ] **Step 2: Run static diff checks**

Run: `git diff --check`.

Expected: no whitespace errors.

- [ ] **Step 3: Review the final diff and status**

Run: `git diff --stat; git status --short` and confirm unrelated user changes remain untouched and no generated files are included.

