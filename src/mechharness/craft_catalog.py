"""Read-only discovery for project tools, assets, methods and evidence."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP


class Catalog:
    def __init__(self, manifest: Path, runtime: Path, skills: Path, bundle_root: Path | None = None):
        manifest = manifest.resolve()
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if data["version"] != 1:
            raise ValueError("Unsupported craft catalog version")
        self.roots = {
            "repo": manifest.parent.parent,
            "runtime": runtime.resolve(),
            "skills": skills.resolve(),
            "legacy_game": (Path.home() / "Desktop" / "myproject" / "vibeworldbench").resolve(),
            "visualizations": (Path.home() / ".codex" / "visualizations").resolve(),
        }
        if bundle_root is not None:
            bundle_root = bundle_root.resolve()
            if not manifest.is_relative_to(bundle_root):
                raise ValueError("The catalog manifest must be inside the Craft root")
            self.roots = {
                "bundle": bundle_root,
                "repo": manifest.parent.parent,
                "runtime": bundle_root / "runtime",
                "skills": bundle_root / "skills",
            }
        self.entries = {}
        for entry in data["entries"]:
            key = entry["id"]
            if key in self.entries:
                raise ValueError(f"Duplicate catalog ID: {key}")
            for link in entry["links"].values():
                self._path(link)
            self.entries[key] = entry
        for entry in self.entries.values():
            for key in entry.get("related", []):
                if key not in self.entries:
                    raise ValueError(f"Unknown related catalog ID: {key}")

    def _path(self, link: str) -> Path:
        name, separator, relative = link.partition(":")
        if not separator or name not in self.roots:
            raise ValueError(f"Unknown root in catalog link: {link}")
        root = self.roots[name]
        path = (root / relative).resolve()
        if not path.is_relative_to(root):
            raise ValueError(f"Path outside catalog root: {link}")
        return path

    def search(self, query: str = "", domain: str = "", kind: str = "", limit: int = 12) -> dict:
        """List compact records. Domain and kind are exact, terms can be Chinese."""
        terms = query.casefold().split()
        matches = []
        for entry in self.entries.values():
            if (domain and domain != entry["domain"]) or (kind and kind != entry["kind"]):
                continue
            searchable = " ".join(entry[k] for k in ("id", "title", "summary", "kind", "domain")).casefold()
            if all(term in searchable for term in terms):
                matches.append({k: entry[k] for k in ("id", "title", "summary", "domain", "kind", "state")})
        return {"total": len(matches), "entries": matches[:max(1, min(50, limit))]}

    def get(self, entry_id: str) -> dict:
        entry = self.entries.get(entry_id)
        if entry is None:
            return {"error": f"Unknown catalog ID: {entry_id}"}
        links = {}
        for label, link in entry["links"].items():
            path = self._path(link)
            links[label] = {"path": path.as_posix(), "exists": path.exists()}
        return {**entry, "links": links}

    def check(self) -> dict:
        """Check link availability. Evidence and release status are separate."""
        missing = []
        link_count = 0
        for key in self.entries:
            for label, link in self.get(key)["links"].items():
                link_count += 1
                if not link["exists"]:
                    missing.append({"id": key, "link": label, "path": link["path"]})
        return {"entries": len(self.entries), "links": link_count, "missing": missing}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--runtime", type=Path, default=None, help="Default: BUNDLE_ROOT/runtime, else $CRAFT_RUNTIME, else <Craft>/runtime")
    parser.add_argument("--skills", type=Path, default=Path.home() / ".codex" / "skills")
    parser.add_argument("--bundle-root", type=Path, help="Restrict active catalog roots to this Craft copy")
    parser.add_argument("--check", action="store_true", help="Check registered paths instead of serving MCP")
    args = parser.parse_args(argv)
    runtime = args.runtime or (args.bundle_root / "runtime" if args.bundle_root else Path(os.environ.get("CRAFT_RUNTIME", args.manifest.resolve().parents[2] / "runtime")))
    catalog = Catalog(args.manifest, runtime, args.skills, args.bundle_root)
    if args.check:
        result = catalog.check()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(bool(result["missing"]))

    mcp = FastMCP(
        "craft_catalog",
        instructions="Find assets, workflows, tools and evidence by domain. Results are metadata, "
        "never file contents. Mechanical tools, Blender and game commands execute separately.",
    )

    @mcp.tool(structured_output=True)
    def catalog_search(query: str = "", domain: str = "", kind: str = "", limit: int = 12) -> dict[str, Any]:
        """Find registered resources. Domains: cad, jaeger, game, shared. Search by terms, then fetch a record by ID."""
        return catalog.search(query, domain, kind, limit)

    @mcp.tool(structured_output=True)
    def catalog_get(entry_id: str) -> dict[str, Any]:
        """Get an item's owner, usage, evidence, related IDs and local path availability."""
        return catalog.get(entry_id)

    mcp.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
