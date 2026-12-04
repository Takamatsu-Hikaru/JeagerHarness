"""Check that docs/READING_GUIDE.md only names things that exist.

Verified: file and folder paths, `module.function` and `Class.method` references, private helper names
(leading underscore), the MCP tool list and the line counts quoted next to module names.
usage: python scripts/check_reading_guide.py   (exit code 1 and a list on any miss)
"""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src" / "mechharness"
GUIDE = ROOT / "docs" / "READING_GUIDE.md"
CLASSES = {"Store": "store.py", "Runtime": "runtime.py", "Data": "workbench/data.py"}
PATH_SUFFIXES = (".py", ".md", ".json", ".html")
# created at run time, so absent from a clean checkout
GENERATED = {".mechanical/", "run.json", "order.md", "log.txt", "checks/", "orders/",
             # folders the workbench looks for inside a registered project
             "notes/", "preview/", "previews/", "renders/", "references/", "refs/", "meshes/",
             "evidence/", "output/", "candidates/", "releases/", "film/"}


def _definitions(path: Path) -> tuple[set[str], dict[str, set[str]]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    top = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    methods = {n.name: {m.name for m in n.body if isinstance(m, ast.FunctionDef)}
               for n in tree.body if isinstance(n, ast.ClassDef)}
    return top, methods


def check() -> list[str]:
    text = GUIDE.read_text(encoding="utf-8")
    tokens = set(re.findall(r"`([^`\n]+)`", text))
    modules = {p.relative_to(SRC).as_posix(): p for p in SRC.rglob("*.py")}
    defs = {name: _definitions(path) for name, path in modules.items()}
    everything = set().union(*(top | set().union(*methods.values(), set()) for top, methods in defs.values()))
    problems = []
    tree_entries = ["/" + q.relative_to(ROOT).as_posix() for q in ROOT.rglob("*")
                    if ".git" not in q.parts and "__pycache__" not in q.parts]

    for token in sorted(tokens):
        if " " in token or "<" in token or token.startswith(("python", "http", "D:/Craft/runtime")):
            continue
        # ---- paths
        if token.endswith("/") or token.endswith(PATH_SUFFIXES):
            candidates = [ROOT / token, SRC / token, Path(token)]
            if token in GENERATED or any(c.exists() for c in candidates):
                continue
            # short names are written relative to the folder named in the same table row
            wanted = "/" + token.rstrip("/")
            if not any(entry.endswith(wanted) for entry in tree_entries):
                problems.append(f"path not found: {token}")
            continue
        # ---- Class.method / module.function
        if re.fullmatch(r"[A-Za-z_][\w/]*\.[A-Za-z_]\w*", token):
            owner, name = token.rsplit(".", 1)
            if owner in CLASSES:
                if name not in defs[CLASSES[owner]][1].get(owner, set()):
                    problems.append(f"method not found: {token}")
            elif f"{owner}.py" in defs:
                if name not in defs[f"{owner}.py"][0]:
                    problems.append(f"function not found: {token}")
            elif owner.split("/")[-1] in ("mechanism_library", "render", "raster") and f"{owner}.py" not in defs:
                problems.append(f"module not found: {token}")
            continue
        # ---- private helpers
        if re.fullmatch(r"_[a-z]\w*", token) and token not in everything:
            problems.append(f"private helper not found: {token}")

    # ---- line counts written as `module.py`（N）
    for name, count in re.findall(r"`([\w/]+\.py)`（(\d+)）", text):
        path = modules.get(name)
        if path is None:
            problems.append(f"module with line count not found: {name}")
        elif len(path.read_text(encoding="utf-8").splitlines()) != int(count):
            problems.append(f"line count for {name}: guide says {count}, "
                            f"file has {len(path.read_text(encoding='utf-8').splitlines())}")

    # ---- MCP tools
    listed = re.search(r"工具名：([^。]+)。", text)
    # tools are nested functions of build_server; `upstream` is an async def
    actual = re.findall(r"^    (?:async )?def ([a-z_]+)\(", (SRC / "mcp_server.py").read_text(encoding="utf-8"), re.M)
    if listed is None:
        problems.append("MCP tool list not found in the guide")
    else:
        named = [w.strip() for w in listed.group(1).split("、")]
        if sorted(named) != sorted(actual):
            problems.append(f"MCP tools differ: guide {sorted(named)} vs source {sorted(actual)}")
    return problems


def main() -> int:
    problems = check()
    for line in problems:
        print(line)
    print("RESULT", "ok" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
