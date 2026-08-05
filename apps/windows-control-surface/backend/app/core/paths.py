"""Repo-root-relative path resolution.

No path in this codebase is hardcoded as an absolute path (see CLAUDE
execution rule: "Do not hardcode absolute file paths"). Every path is
resolved relative to the repository root, found by walking up from this
file until a marker only the repo root has is found.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

_ROOT_MARKERS = ("PRIVACY.md", ".git")


@lru_cache(maxsize=1)
def repo_root() -> Path:
    here = Path(__file__).resolve()
    for candidate in (here, *here.parents):
        if all((candidate / marker).exists() for marker in ("PRIVACY.md",)):
            return candidate
        if (candidate / ".git").exists():
            return candidate
    raise RuntimeError(
        "Could not locate the Seventh Sense repository root by walking up "
        f"from {here}. Expected to find PRIVACY.md or a .git directory."
    )


def backend_root() -> Path:
    return Path(__file__).resolve().parents[2]


def backend_config_dir() -> Path:
    return backend_root() / "configs"


def frontend_dist_dir() -> Path:
    return backend_root().parent / "dist"


def scoring_engine_dir() -> Path:
    return repo_root() / "models" / "scoring-engine"


def artifacts_dir() -> Path:
    d = scoring_engine_dir() / "artifacts"
    d.mkdir(parents=True, exist_ok=True)
    return d


def reports_dir() -> Path:
    d = scoring_engine_dir() / "reports"
    d.mkdir(parents=True, exist_ok=True)
    return d


def data_dir() -> Path:
    return repo_root() / "data"


def sample_data_path() -> Path:
    return data_dir() / "sample" / "demo_cognitive_state.csv"


def var_dir() -> Path:
    """Runtime state (SQLite DB, logs) — gitignored, created on first use."""
    d = backend_root() / "var"
    d.mkdir(parents=True, exist_ok=True)
    return d


def sqlite_path() -> Path:
    return var_dir() / "seventh_sense.db"
