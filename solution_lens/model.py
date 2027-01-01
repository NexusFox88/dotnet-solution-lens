"""Derive relationships from solution membership and direct project references."""

import re
from collections import Counter, defaultdict
from pathlib import Path


def inside(base, path):
    path = path.replace("\\", "/")
    if (
        path.startswith("/")
        or re.match("^[a-zA-Z]:", path)
        or any(ord(ch) < 32 for ch in path)
    ):
        raise ValueError("Project paths must be relative")
    file = (base / path).resolve()
    if not file.is_relative_to(base) or file.suffix.lower() not in (
        ".csproj",
        ".fsproj",
        ".vbproj",
    ):
        raise ValueError("Project outside solution directory")
    return file


def model(solution, reports):
    base = solution.parent
    paths = set(reports)
    projects = []
    shared = defaultdict(set)
    counts = Counter(p.stem for p in paths)
    for p, report in sorted(reports.items()):
        key = p.relative_to(base).as_posix()
        name = key if counts[p.stem] > 1 else p.stem
        row = dict(
            id=key,
            name=name,
            available=False,
            refs=[],
            external=0,
            frameworks=[],
            packages=[],
            output="",
        )
        projects.append(row)
        if not report or not report.get("success"):
            continue
        if Path(report["projectPath"]).resolve() != p:
            continue
        refs = set()
        for ref in report["projectReferences"]:
            target = (p.parent / ref["path"].replace("\\", "/")).resolve()
            if target in paths:
                refs.add(target.relative_to(base).as_posix())
            else:
                row["external"] += 1
        row.update(
            available=True,
            refs=sorted(refs),
            output=report.get("outputType") or "",
            frameworks=report["targetFrameworks"],
        )
        for pkg in report["packageReferences"]:
            item = dict(name=pkg["name"], version=pkg.get("version") or "Not specified")
            if item not in row["packages"]:
                row["packages"].append(item)
                shared[item["name"].casefold()].add(key)
        row["packages"].sort(key=lambda x: x["name"].casefold())
    for row in projects:
        for item in row["packages"]:
            item["users"] = sorted(shared[item["name"].casefold()])
    return dict(
        solution=solution.name,
        projects=projects,
        shared=sum(len(v) > 1 for v in shared.values()),
        edges=sum(len(p["refs"]) for p in projects),
    )
