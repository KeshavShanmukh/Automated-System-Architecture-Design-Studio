"""Safe, non-executing multi-language static codebase architecture analyzer (10 languages)."""

from __future__ import annotations

import ast
import os
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import networkx as nx
from radon.complexity import cc_visit
from radon.metrics import mi_visit

LANGUAGE_BY_EXT: dict[str, str] = {
    ".py": "Python",
    ".java": "Java",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".c": "C",
    ".h": "C",
    ".cpp": "C++",
    ".cc": "C++",
    ".hpp": "C++",
    ".cs": "C#",
    ".go": "Go",
    ".php": "PHP",
    ".rb": "Ruby",
}

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "target", "bin", "obj"}


@dataclass
class ParsedModuleInfo:
    path: str
    language: str
    loc: int
    imports: list[str] = field(default_factory=list)
    classes: list[str] = field(default_factory=list)
    functions: list[str] = field(default_factory=list)
    avg_complexity: float = 1.0
    maintainability_index: float = 100.0
    unsupported_syntax_notes: list[str] = field(default_factory=list)


def _estimate_branch_complexity(source: str) -> float:
    branch_tokens = re.findall(r"\b(if|else if|elif|for|while|case|catch|switch|\?\s*:|&&|\|\|)\b", source)
    func_tokens = re.findall(r"\b(def|function|func|class|public|private|protected|fn)\b", source)
    return round(1.0 + len(branch_tokens) / max(1, len(func_tokens)), 2)


def _estimate_maintainability(loc: int, complexity: float) -> float:
    raw = 100.0 - (complexity * 3.2) - (min(loc, 1200) / 30.0)
    return round(max(0.0, min(100.0, raw)), 2)


def _parse_python(rel_path: str, content: str) -> ParsedModuleInfo:
    lines = [ln for ln in content.splitlines() if ln.strip() and not ln.strip().startswith("#")]
    imports: list[str] = []
    classes: list[str] = []
    functions: list[str] = []
    notes: list[str] = []

    try:
        tree = ast.parse(content)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imports.append(node.module)
            elif isinstance(node, ast.ClassDef):
                classes.append(node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                functions.append(node.name)
    except SyntaxError as exc:
        notes.append(f"Python syntax error at line {exc.lineno}: {exc.msg}")

    avg_cc = 1.0
    mi_score = 100.0
    try:
        blocks = cc_visit(content)
        if blocks:
            avg_cc = round(sum(b.complexity for b in blocks) / len(blocks), 2)
        mi_score = round(float(mi_visit(content, multi=True)), 2)
    except Exception:
        avg_cc = _estimate_branch_complexity(content)
        mi_score = _estimate_maintainability(len(lines), avg_cc)

    return ParsedModuleInfo(
        path=rel_path,
        language="Python",
        loc=len(lines),
        imports=sorted(set(imports)),
        classes=classes,
        functions=functions,
        avg_complexity=avg_cc,
        maintainability_index=mi_score,
        unsupported_syntax_notes=notes,
    )


def _parse_generic_language(rel_path: str, lang: str, content: str) -> ParsedModuleInfo:
    lines = [ln for ln in content.splitlines() if ln.strip() and not ln.strip().startswith(("//", "#", "/*", "*"))]
    imports: list[str] = []
    classes: list[str] = []
    functions: list[str] = []
    notes: list[str] = []

    if lang in {"JavaScript", "TypeScript"}:
        imports.extend(re.findall(r"""import\s+.*?\s+from\s+['"]([^'"]+)['"]""", content))
        imports.extend(re.findall(r"""require\(\s*['"]([^'"]+)['"]\s*\)""", content))
        classes.extend(re.findall(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)", content))
        functions.extend(re.findall(r"\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)", content))
        functions.extend(re.findall(r"\b(?:const|let)\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>", content))
    elif lang == "Java":
        imports.extend(re.findall(r"^\s*import\s+(?:static\s+)?([A-Za-z0-9_.*]+)\s*;", content, re.M))
        classes.extend(re.findall(r"\b(?:class|interface|enum|record)\s+([A-Za-z_][A-Za-z0-9_]*)", content))
        functions.extend(re.findall(r"(?:public|private|protected)\s+(?:static\s+)?[A-Za-z0-9_<>\[\]]+\s+([a-zA-Z_][A-Za-z0-9_]*)\s*\(", content))
    elif lang in {"C", "C++"}:
        imports.extend(re.findall(r'^\s*#include\s+[<"]([^>"]+)[>"]', content, re.M))
        classes.extend(re.findall(r"\b(?:class|struct)\s+([A-Za-z_][A-Za-z0-9_]*)", content))
        functions.extend(re.findall(r"^[A-Za-z_][A-Za-z0-9_:*&<>\s]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\([^;]*\)\s*\{", content, re.M))
    elif lang == "C#":
        imports.extend(re.findall(r"^\s*using\s+([A-Za-z0-9_.]+)\s*;", content, re.M))
        classes.extend(re.findall(r"\b(?:class|interface|struct|record)\s+([A-Za-z_][A-Za-z0-9_]*)", content))
        functions.extend(re.findall(r"(?:public|private|internal|protected)\s+(?:async\s+)?[A-Za-z0-9_<>\[\]?]+\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", content))
    elif lang == "Go":
        for blk in re.findall(r"import\s*\((.*?)\)", content, re.S):
            imports.extend(re.findall(r'"([^"]+)"', blk))
        imports.extend(re.findall(r'^\s*import\s+"([^"]+)"', content, re.M))
        classes.extend(re.findall(r"\btype\s+([A-Za-z_][A-Za-z0-9_]*)\s+(?:struct|interface)", content))
        functions.extend(re.findall(r"^\s*func\s+(?:\([^)]+\)\s*)?([A-Za-z_][A-Za-z0-9_]*)\s*\(", content, re.M))
    elif lang == "PHP":
        imports.extend(re.findall(r"^\s*use\s+([A-Za-z0-9_\\]+)\s*;", content, re.M))
        imports.extend(re.findall(r"""(?:require|include)(?:_once)?\s*\(?\s*['"]([^'"]+)['"]""", content))
        classes.extend(re.findall(r"\b(?:class|interface|trait)\s+([A-Za-z_][A-Za-z0-9_]*)", content))
        functions.extend(re.findall(r"\bfunction\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", content))
    elif lang == "Ruby":
        imports.extend(re.findall(r"""^\s*require(?:_relative)?\s+['"]([^'"]+)['"]""", content, re.M))
        classes.extend(re.findall(r"^\s*(?:class|module)\s+([A-Za-z_][A-Za-z0-9_:]*)", content, re.M))
        functions.extend(re.findall(r"^\s*def\s+([A-Za-z_][A-Za-z0-9_!?]*)", content, re.M))

    if "{{" in content or "eval(" in content:
        notes.append("Dynamic template or meta-programming construct detected; static edge resolution partial.")

    cc = _estimate_branch_complexity(content)
    mi = _estimate_maintainability(len(lines), cc)
    return ParsedModuleInfo(
        path=rel_path,
        language=lang,
        loc=len(lines),
        imports=sorted(set(imports)),
        classes=sorted(set(classes)),
        functions=sorted(set(functions)),
        avg_complexity=cc,
        maintainability_index=mi,
        unsupported_syntax_notes=notes,
    )


def analyze_codebase_directory(root_dir: Path) -> dict[str, Any]:
    """Statically analyze a directory without executing any uploaded code."""
    modules: list[ParsedModuleInfo] = []
    lang_counts: dict[str, dict[str, int]] = defaultdict(lambda: {"files": 0, "loc": 0})
    folder_tree: set[str] = set()

    for dirpath, dirnames, filenames in os.walk(root_dir):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        rel_dir = str(Path(dirpath).relative_to(root_dir)).replace("\\", "/")
        if rel_dir != ".":
            folder_tree.add(rel_dir)
        for fname in filenames:
            fpath = Path(dirpath) / fname
            ext = fpath.suffix.lower()
            if ext not in LANGUAGE_BY_EXT:
                continue
            lang = LANGUAGE_BY_EXT[ext]
            rel_path = str(fpath.relative_to(root_dir)).replace("\\", "/")
            try:
                content = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            parsed = _parse_python(rel_path, content) if lang == "Python" else _parse_generic_language(rel_path, lang, content)
            modules.append(parsed)
            lang_counts[lang]["files"] += 1
            lang_counts[lang]["loc"] += parsed.loc

    # Build internal module dependency graph
    graph = nx.DiGraph()
    stem_to_path: dict[str, str] = {}
    for m in modules:
        graph.add_node(m.path, language=m.language, loc=m.loc)
        no_ext = m.path.rsplit(".", 1)[0]
        dotted = no_ext.replace("/", ".")
        stem_to_path[no_ext] = m.path
        stem_to_path[dotted] = m.path
        stem_to_path[Path(m.path).stem] = m.path

    internal_edges: list[dict[str, str]] = []
    external_deps: set[str] = set()
    for m in modules:
        for imp in m.imports:
            norm_imp = imp.lstrip("./").replace("/", ".")
            target = stem_to_path.get(norm_imp) or stem_to_path.get(imp) or stem_to_path.get(imp.split(".")[-1])
            if target and target != m.path:
                graph.add_edge(m.path, target)
                internal_edges.append({"source": m.path, "target": target})
            else:
                external_deps.add(imp.split(".")[0].split("/")[0])

    cycles = [list(c) for c in list(nx.simple_cycles(graph))[:20]] if graph.number_of_nodes() > 0 else []

    # Detect architectural violations from folder/layer naming
    violations: list[dict[str, str]] = []
    for edge in internal_edges:
        src_low = edge["source"].lower()
        tgt_low = edge["target"].lower()
        if any(k in src_low for k in ("ui", "view", "page", "component", "controller")) and any(
            k in tgt_low for k in ("db", "database", "sql", "repository", "model")
        ):
            if "service" not in src_low:
                violations.append(
                    {
                        "type": "layer_bypass",
                        "severity": "high",
                        "source": edge["source"],
                        "target": edge["target"],
                        "message": f"Presentation/Controller module '{edge['source']}' directly imports persistence module '{edge['target']}'.",
                    }
                )
    for m in modules:
        if m.avg_complexity >= 10:
            violations.append(
                {
                    "type": "high_complexity",
                    "severity": "medium",
                    "source": m.path,
                    "target": m.path,
                    "message": f"Module '{m.path}' has elevated average cyclomatic complexity ({m.avg_complexity}).",
                }
            )

    total_loc = sum(m.loc for m in modules)
    avg_mi = round(sum(m.maintainability_index for m in modules) / max(1, len(modules)), 2)

    return {
        "total_files": len(modules),
        "total_loc": total_loc,
        "languages": dict(sorted(lang_counts.items())),
        "folders": sorted(folder_tree)[:200],
        "external_dependencies": sorted(external_deps)[:100],
        "internal_edges": internal_edges[:500],
        "circular_imports": cycles,
        "average_maintainability_index": avg_mi,
        "violations": violations[:100],
        "modules": [asdict(m) for m in modules[:300]],
    }
