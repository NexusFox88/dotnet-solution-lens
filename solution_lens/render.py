"""Small, complete project maps only. Fall back to the dependency list on ambiguity."""

import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from xml.etree import ElementTree


def plan(data, narrow=False):
    rows = data["projects"]
    if not rows or len(rows) > 8 or data["edges"] > 12:
        return None
    ids = {p["id"]: f"p{i}" for i, p in enumerate(rows)}
    incoming = {k: set() for k in ids}
    edges = []
    for row in rows:
        for target in row["refs"]:
            edges.append((ids[row["id"]], ids[target]))
            incoming[target].add(row["id"])
    levels = {}
    while len(levels) < len(rows):
        ready = [
            k
            for k, prev in incoming.items()
            if k not in levels and prev <= levels.keys()
        ]
        if not ready:
            return None
        for key in ready:
            levels[key] = max([levels[p] + 1 for p in incoming[key]], default=0)
    parts = []
    for i, row in enumerate(rows):
        key = row["id"]
        if not re.fullmatch(r"[\w./ -]{1,40}", row["name"]):
            return None
        level = levels[key]
        peers = [x for x, v in levels.items() if v == level]
        y = (peers.index(key) * 2 + 1 - len(peers)) * 86
        title = row["name"]
        if narrow:
            x = (peers.index(key) * 2 + 1 - len(peers)) * (width(rows) + 60) // 2
            y = level * 156
        else:
            x = level * (width(rows) + 144)
        color = "#5A39BF" if row["refs"] else "#F3F1FA"
        if not row["available"]:
            color = "#FFF0D7"
        parts.append(
            dict(
                id=ids[key],
                label=title,
                shape="rectangle",
                geom=dict(w=width(rows), d=76 if narrow else 104, h=12),
                offset=dict(wx=x, wy=y, wz=0),
                style=dict(
                    palette=dict(top=color, left=color, right=color),
                    stroke=dict(
                        width=2, color="#684FBC" if row["available"] else "#955C20"
                    ),
                    text=dict(
                        family="Arial",
                        orient="face",
                        size=24,
                        weight="600",
                        color="#FFFFFF" if row["refs"] else "#282341",
                    ),
                ),
            )
        )
    links = [
        {
            "from": a + (".port-front" if narrow else ".port-right"),
            "to": b + (".port-back" if narrow else ".port-left"),
            "stroke": {"width": 4, "color": "#534894"},
            "arrow": "triangle",
            "routing": "orthogonal2",
        }
        for a, b in edges
    ]
    return dict(
        canvas=dict(
            projection="top",
            iconMode="face",
            aspectRatio=-1,
            padding=18,
            background="#FAF9FE",
        ),
        nodes=dict(solution=dict(shape="composite", parts=parts, connectors=links)),
    ), edges


def width(rows):
    return max(256, 32 + 16 * max(len(r["name"]) for r in rows))


def render(data, narrow=False):
    exe = shutil.which("isotopo")
    spec = plan(data, narrow)
    if not exe or not spec:
        return None
    scene, edges = spec
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "project.yaml"
        src.write_text(json.dumps(scene))
        dst = Path(tmp) / "report"
        p = subprocess.run(
            [exe, "render", "--no-repair", src, dst], timeout=12, capture_output=True
        )
        if p.returncode:
            return None
        svg = (dst / "topology.svg").read_text()
        root = ElementTree.fromstring(svg)
        observed = [
            (e.get("data-from"), e.get("data-to"))
            for e in root.findall(".//*[@data-from]")
        ]
        nodes = [e.get("data-part-id") for e in root.findall(".//*[@data-part-id]")]
        if sorted(observed) != sorted(edges) or sorted(nodes) != sorted(
            "p" + str(i) for i in range(len(data["projects"]))
        ):
            return None
        if len(svg.encode()) > 100_000:
            return None
        return svg
