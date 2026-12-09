"""Execução de operações Git, sem scripts, filtros externos ou submódulos."""

import os
from pathlib import Path
import subprocess


class GitError(RuntimeError):
    pass


def run_git(*args: str, cwd: Path | None = None) -> bytes:
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR"}
        and not key.startswith("GIT_CONFIG")
    }
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
    try:
        result = subprocess.run(
            ["git", "-c", "core.autocrlf=false", "-c", f"core.hooksPath={os.devnull}", *args],
            cwd=cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
        )
    except FileNotFoundError as error:
        raise GitError("Git não encontrado no PATH.") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.decode("utf-8", errors="replace").strip()
        raise GitError(detail or f"Git terminou com código {error.returncode}.") from error
    return result.stdout


def clone_repository(url: str, folder: Path) -> None:
    run_git("clone", "--depth=1", "--template=", "--no-recurse-submodules", "--", url, str(folder))
