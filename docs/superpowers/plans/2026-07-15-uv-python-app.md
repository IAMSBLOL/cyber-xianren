# uv Python Application Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Initialize the repository as a runnable Python 3.11 application managed entirely by `uv`, with strict linting, type checking, and tests.

**Architecture:** Use a packaged `src` layout so `uv` installs the application module into its managed environment. Keep the initial behavior to one typed `main()` function exposed through `python -m cyber_xianren`, and lock that observable behavior with a subprocess test.

**Tech Stack:** Python 3.11, uv, pytest, pytest-cov, Ruff, basedpyright

---

### Task 1: Initialize uv project metadata

**Files:**
- Create: `.python-version`
- Create: `.gitignore`
- Create: `pyproject.toml`
- Create: `src/cyber_xianren/__init__.py`
- Create: `src/cyber_xianren/__main__.py`
- Create: `uv.lock`

- [x] **Step 1: Inspect the installed uv initializer options**

Run: `uv init --help`

Expected: help includes application, package, project name, Python version, and readme options.

- [x] **Step 2: Initialize the packaged application**

Run: `uv init --app --package --name cyber-xianren --python 3.11 --no-readme .`

Expected: uv creates `pyproject.toml`, `.python-version`, and `src/cyber_xianren/` without replacing `README.MD`.

- [x] **Step 3: Configure strict development tooling**

Set `pyproject.toml` to use Python `>=3.11`, add a `dev` dependency group containing `basedpyright`, `pytest`, `pytest-cov`, and `ruff`, then configure:

```toml
[tool.basedpyright]
typeCheckingMode = "all"
pythonVersion = "3.11"
pythonPlatform = "All"
include = ["src", "tests"]

[tool.ruff]
target-version = "py311"
line-length = 88
src = ["src", "tests"]

[tool.ruff.lint]
select = ["ALL"]
ignore = ["COM812", "ISC001", "D203", "D213", "CPY001"]

[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
addopts = ["-ra", "--strict-config", "--strict-markers"]
filterwarnings = ["error"]
```

- [x] **Step 4: Resolve and install the environment**

Run: `uv sync`

Expected: `.venv` and `uv.lock` are created successfully with Python 3.11 and all development tools installed.

### Task 2: Lock the application behavior with TDD

**Files:**
- Create: `tests/test_app.py`
- Modify: `src/cyber_xianren/__main__.py`

- [x] **Step 1: Write the failing subprocess test**

```python
from __future__ import annotations

import subprocess
import sys


def test_module_prints_startup_message() -> None:
    # Given: the application package is installed in the uv environment.
    command = [sys.executable, "-m", "cyber_xianren"]

    # When: the module entry point is executed through Python.
    result = subprocess.run(command, check=False, capture_output=True, text=True)

    # Then: it exits successfully and prints the expected observable message.
    assert result.returncode == 0
    assert result.stdout == "Cyber Xianren is ready.\n"
    assert result.stderr == ""
```

- [x] **Step 2: Run the test and confirm the red state**

Run: `uv run pytest tests/test_app.py -v`

Expected: FAIL because the generated module does not yet print `Cyber Xianren is ready.`.

- [x] **Step 3: Implement the minimal module entry point**

```python
"""Runnable module entry point for Cyber Xianren."""

from typing import Final

STARTUP_MESSAGE: Final = "Cyber Xianren is ready."


def main() -> None:
    """Run the initial application entry point."""
    print(STARTUP_MESSAGE)


if __name__ == "__main__":
    main()
```

- [x] **Step 4: Run the focused test and confirm the green state**

Run: `uv run pytest tests/test_app.py -v`

Expected: one passing test.

### Task 3: Document and verify the initialized project

**Files:**
- Modify: `README.MD`

- [x] **Step 1: Document the uv workflow**

Add prerequisites and the exact commands for environment setup, application execution, testing, formatting, linting, and type checking:

```bash
uv sync
uv run python -m cyber_xianren
uv run pytest
uv run ruff format .
uv run ruff check .
uv run basedpyright
```

- [x] **Step 2: Run the complete static and test gates**

Run: `uv run ruff format . && uv run ruff check . && uv run basedpyright && uv run pytest`

Expected: all commands exit successfully.

- [x] **Step 3: Drive the application through its real surface**

Run: `uv run python -m cyber_xianren`

Expected output: `Cyber Xianren is ready.`

- [x] **Step 4: Review generated and modified files**

Run: `git status --short && git diff --check`

Expected: only the approved project scaffold and documentation are changed, with no whitespace errors.
