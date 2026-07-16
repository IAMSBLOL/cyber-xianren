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
