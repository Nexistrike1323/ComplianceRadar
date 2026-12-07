from __future__ import annotations

import platform
import shutil
import sys
from typing import Any, Dict


def check_all() -> Dict[str, Any]:
    return {
        "os": platform.platform(),
        "python_version": sys.version.split()[0],
        "python_ok": sys.version_info >= (3, 11),
        "node_path": shutil.which("node") or "MISSING (Install Node.js 18+)",
        "npm_path": shutil.which("npm") or "MISSING",
        "git_path": shutil.which("git") or "Optional",
        "docker_or_podman": shutil.which("podman") or shutil.which("docker") or "Optional (Portable SQLite mode available)",
        "ollama_path": shutil.which("ollama") or "Optional (Install Ollama for local Qwen 2.5 3B)",
    }


if __name__ == "__main__":
    import json
    print(json.dumps(check_all(), indent=2))
