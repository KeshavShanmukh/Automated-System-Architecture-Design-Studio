"""Production LOC & duplication metrics integration for the platform Admin API."""

from __future__ import annotations

import importlib.util
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any


def get_platform_loc_report() -> dict[str, Any]:
    repo_root = Path(__file__).resolve().parents[4]
    script_path = repo_root / "scripts" / "loc_counter.py"
    if not script_path.exists():
        return {"error": "loc_counter.py not found", "production_executable_loc": 0}
    spec = importlib.util.spec_from_file_location("loc_counter", script_path)
    if not spec or not spec.loader:
        return {"error": "Unable to load loc_counter.py", "production_executable_loc": 0}
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    report = mod.measure_repository(repo_root)
    return asdict(report)
