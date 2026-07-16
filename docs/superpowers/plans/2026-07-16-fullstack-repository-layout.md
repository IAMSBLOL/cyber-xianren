# Full-Stack Repository Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Move the existing uv-managed Python application into `backend/` and create a placeholder-only `frontend/` while preserving behavior and the repository-level CodeGraph index.

**Architecture:** Keep one Git and CodeGraph root for the full repository. Isolate Python project metadata, source, tests, lockfile, and virtual environment under `backend/`; reserve `frontend/` for a later independent frontend toolchain.

**Tech Stack:** Python 3.11, uv, pytest, Ruff, basedpyright, CodeGraph

---

### Task 1: Establish the migration baseline

**Files:**
- Read: `pyproject.toml`
- Read: `tests/test_app.py`

- [x] **Step 1: Verify the current backend behavior**

Run: `uv run pytest -v`

Expected: one passing test.

- [x] **Step 2: Verify the current application entry point**

Run: `uv run python -m cyber_xianren`

Expected: `Cyber Xianren is ready.`

- [x] **Step 3: Confirm the structural red state**

Run: `Test-Path backend/pyproject.toml`

Expected: `False`, proving the requested backend layout does not exist yet.

### Task 2: Move the Python project and create the frontend placeholder

**Files:**
- Move: `.python-version` to `backend/.python-version`
- Move: `pyproject.toml` to `backend/pyproject.toml`
- Move: `uv.lock` to `backend/uv.lock`
- Move: `src/` to `backend/src/`
- Move: `tests/` to `backend/tests/`
- Create: `frontend/.gitkeep`

- [x] **Step 1: Resolve and validate all source and destination paths**

Resolve the repository root and each move target, and confirm every resulting path remains under `D:\code2026\cyber-xianren`.

- [x] **Step 2: Create the two top-level application directories**

Create `backend/` and `frontend/` without altering `.codegraph/`, `docs/`, `.gitignore`, or `README.MD`.

- [x] **Step 3: Move the explicit Python project paths**

Move only `.python-version`, `pyproject.toml`, `uv.lock`, `src/`, and `tests/` into `backend/`.

- [x] **Step 4: Create the frontend placeholder**

Create an empty `frontend/.gitkeep` file. Do not create `package.json`, source files, dependencies, or build output.

### Task 3: Rebuild and verify the backend environment

**Files:**
- Create: `backend/.venv/` through uv
- Remove: root `.venv/` after the new environment passes verification

- [x] **Step 1: Rebuild the environment from the moved lockfile**

Run: `uv --directory backend sync`

Expected: `backend/.venv` is created and `backend/uv.lock` remains consistent.

- [x] **Step 2: Verify the focused test after the move**

Run: `uv --directory backend run pytest tests/test_app.py -v`

Expected: one passing test.

- [x] **Step 3: Verify the application through its real surface**

Run: `uv --directory backend run python -m cyber_xianren`

Expected: `Cyber Xianren is ready.`

- [x] **Step 4: Remove the obsolete root virtual environment**

After confirming `backend/.venv` works, resolve the absolute root `.venv` path, verify it is inside the repository and is not `backend/.venv`, then remove it recursively.

### Task 4: Update repository documentation and run final gates

**Files:**
- Modify: `README.MD`

- [x] **Step 1: Document the full-stack layout and new backend commands**

Document `backend/`, placeholder `frontend/`, and the `uv --project backend ...` workflow. State that CodeGraph remains repository-scoped.

- [x] **Step 2: Confirm the structural green state**

Verify `backend/pyproject.toml`, `backend/src/`, `backend/tests/`, and `frontend/.gitkeep` exist; verify root `pyproject.toml`, `src/`, `tests/`, `.python-version`, `uv.lock`, and `.venv` do not exist.

- [x] **Step 3: Run all backend quality gates**

Run:

```powershell
uv --directory backend sync --check
uv --directory backend run ruff format --check .
uv --directory backend run ruff check .
uv --directory backend run basedpyright
uv --directory backend run pytest -v
```

Expected: every command exits successfully with one passing test and zero lint/type errors.

- [x] **Step 4: Verify CodeGraph and Git state**

Confirm `.codegraph/codegraph.db` remains at the repository root, then run `git status --short` and `git diff --check` to ensure there are no migration artifacts or whitespace errors.
