#!/usr/bin/env python3
"""
Independent Production LOC & Duplication Measurement Engine for ASADS.

Measures:
- Production file count, physical LOC, and executable LOC (excluding comments & blank lines)
- Language-wise and module-wise breakdowns
- Test LOC separately
- Generated LOC separately
- Block-level duplicate code statistics (5-line normalized sliding window)

Strictly excludes node_modules, virtualenvs, build outputs, caches, and binaries.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Iterable

EXCLUDED_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "coverage",
    "htmlcov",
    "playwright-report",
    "test-results",
    "storage",
    "logs",
}

LANGUAGE_EXTENSIONS: dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".css": "CSS",
    ".scss": "CSS",
    ".html": "HTML",
    ".sql": "SQL",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".yml": "YAML",
    ".yaml": "YAML",
}

TEST_MARKERS = (
    "/tests/",
    "\\tests\\",
    "/e2e/",
    "\\e2e\\",
    ".test.",
    ".spec.",
    "test_",
    "_test.",
)

GENERATED_MARKERS = (
    "/alembic/versions/",
    "\\alembic\\versions\\",
    ".generated.",
    "openapi.json",
)


@dataclass
class FileMetric:
    path: str
    category: str  # production | test | generated
    language: str
    module: str
    physical_lines: int
    blank_lines: int
    comment_lines: int
    executable_lines: int


@dataclass
class LocReport:
    root: str
    production_file_count: int = 0
    production_physical_loc: int = 0
    production_executable_loc: int = 0
    test_file_count: int = 0
    test_executable_loc: int = 0
    generated_file_count: int = 0
    generated_executable_loc: int = 0
    language_breakdown: dict[str, dict[str, int]] = field(default_factory=dict)
    module_breakdown: dict[str, dict[str, int]] = field(default_factory=dict)
    duplicate_blocks_count: int = 0
    duplicate_lines_estimate: int = 0
    duplication_ratio_pct: float = 0.0
    target_production_loc: int = 500_000
    target_completion_pct: float = 0.0


def classify_file(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/").lower()
    if any(m.replace("\\", "/") in norm for m in GENERATED_MARKERS):
        return "generated"
    filename = os.path.basename(norm)
    if any(m.replace("\\", "/") in norm for m in TEST_MARKERS) or filename.startswith("test_"):
        return "test"
    return "production"


def resolve_module(rel_path: str) -> str:
    norm = rel_path.replace("\\", "/")
    parts = norm.split("/")
    if norm.startswith("backend/app/"):
        if len(parts) >= 4 and parts[2] == "engines":
            return f"backend/engines/{parts[3]}"
        if len(parts) >= 3:
            return f"backend/{parts[2]}"
    if norm.startswith("frontend/src/"):
        if len(parts) >= 3:
            return f"frontend/{parts[2]}"
    if norm.startswith("scripts/"):
        return "scripts"
    return parts[0] if parts else "root"


def analyze_lines(content: str, language: str) -> tuple[int, int, int, int, list[str]]:
    lines = content.splitlines()
    physical = len(lines)
    blank = 0
    comments = 0
    executable = 0
    normalized_exec: list[str] = []
    in_block_comment = False
    in_py_docstring = False
    py_doc_delim = ""

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            blank += 1
            continue

        if language == "Python":
            if in_py_docstring:
                comments += 1
                if py_doc_delim in stripped:
                    in_py_docstring = False
                continue
            if stripped.startswith("#"):
                comments += 1
                continue
            if stripped.startswith('"""') or stripped.startswith("'''"):
                delim = '"""' if stripped.startswith('"""') else "'''"
                comments += 1
                if stripped.count(delim) == 1:
                    in_py_docstring = True
                    py_doc_delim = delim
                continue
        elif language in {"TypeScript", "JavaScript", "CSS", "SQL"}:
            if in_block_comment:
                comments += 1
                if "*/" in stripped:
                    in_block_comment = False
                continue
            if stripped.startswith("//") or (language == "SQL" and stripped.startswith("--")):
                comments += 1
                continue
            if stripped.startswith("/*"):
                comments += 1
                if "*/" not in stripped:
                    in_block_comment = True
                continue
        elif language in {"YAML", "Shell", "PowerShell"}:
            if stripped.startswith("#"):
                comments += 1
                continue

        executable += 1
        normalized_exec.append(" ".join(stripped.split()))

    return physical, blank, comments, executable, normalized_exec


def iter_source_files(root: Path) -> Iterable[Path]:
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDED_DIRS and not d.startswith(".")]
        for fname in filenames:
            p = Path(dirpath) / fname
            if p.suffix.lower() in LANGUAGE_EXTENSIONS:
                yield p


def measure_repository(root: Path, window_size: int = 6) -> LocReport:
    report = LocReport(root=str(root))
    lang_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "physical": 0, "executable": 0})
    mod_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "physical": 0, "executable": 0})

    block_occurrences: dict[str, set[str]] = defaultdict(set)
    duplicate_line_markers: set[tuple[str, int]] = set()

    for file_path in iter_source_files(root):
        rel = str(file_path.relative_to(root))
        lang = LANGUAGE_EXTENSIONS[file_path.suffix.lower()]
        category = classify_file(rel)
        module = resolve_module(rel)

        try:
            content = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue

        physical, blank, comments, executable, norm_lines = analyze_lines(content, lang)

        if category == "production":
            report.production_file_count += 1
            report.production_physical_loc += physical
            report.production_executable_loc += executable
            lang_stats[lang]["files"] += 1
            lang_stats[lang]["physical"] += physical
            lang_stats[lang]["executable"] += executable
            mod_stats[module]["files"] += 1
            mod_stats[module]["physical"] += physical
            mod_stats[module]["executable"] += executable

            if len(norm_lines) >= window_size:
                for idx in range(len(norm_lines) - window_size + 1):
                    window = "\n".join(norm_lines[idx : idx + window_size])
                    digest = hashlib.blake2b(window.encode("utf-8"), digest_size=12).hexdigest()
                    block_occurrences[digest].add(f"{rel}:{idx}")
                    if len(block_occurrences[digest]) > 1:
                        for offset in range(window_size):
                            duplicate_line_markers.add((rel, idx + offset))
        elif category == "test":
            report.test_file_count += 1
            report.test_executable_loc += executable
        else:
            report.generated_file_count += 1
            report.generated_executable_loc += executable

    dup_blocks = sum(1 for locs in block_occurrences.values() if len({loc.split(":")[0] for loc in locs}) > 1)
    report.language_breakdown = dict(sorted(lang_stats.items()))
    report.module_breakdown = dict(sorted(mod_stats.items()))
    report.duplicate_blocks_count = dup_blocks
    report.duplicate_lines_estimate = len(duplicate_line_markers)
    if report.production_executable_loc > 0:
        report.duplication_ratio_pct = round(
            (report.duplicate_lines_estimate / report.production_executable_loc) * 100.0, 2
        )
        report.target_completion_pct = round(
            (report.production_executable_loc / report.target_production_loc) * 100.0, 2
        )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure genuine production LOC for ASADS.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--json", action="store_true", help="Output JSON report")
    args = parser.parse_args()

    report = measure_repository(args.root)
    if args.json:
        print(json.dumps(asdict(report), indent=2))
        return

    print("=== ASADS Production LOC Audit ===")
    print(f"Production files:          {report.production_file_count}")
    print(f"Production physical LOC:   {report.production_physical_loc}")
    print(f"Production executable LOC: {report.production_executable_loc}")
    print(f"500K Target progress:      {report.target_completion_pct}%")
    print(f"Test files / exec LOC:     {report.test_file_count} / {report.test_executable_loc}")
    print(f"Generated files / LOC:     {report.generated_file_count} / {report.generated_executable_loc}")
    print(f"Cross-file dup blocks:     {report.duplicate_blocks_count} (~{report.duplication_ratio_pct}%)")
    print("\n--- Language Breakdown ---")
    for lang, stats in report.language_breakdown.items():
        print(f"  {lang:<14} files={stats['files']:<4} exec_loc={stats['executable']}")
    print("\n--- Module Breakdown ---")
    for mod, stats in report.module_breakdown.items():
        print(f"  {mod:<28} files={stats['files']:<4} exec_loc={stats['executable']}")


if __name__ == "__main__":
    main()
