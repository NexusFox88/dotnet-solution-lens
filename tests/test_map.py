import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from solution_lens.model import inside, model
from solution_lens.render import plan, render


def project(path, refs=(), version="1"):
    return dict(
        success=True,
        projectPath=str(path),
        targetFrameworks=["net10.0"],
        projectReferences=[{"path": ref} for ref in refs],
        packageReferences=[dict(name="Shared.Lib", version=version)],
    )


class Maps(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.s = self.root / "Demo.slnx"
        self.a = self.root / "src/Lib.csproj"
        self.b = self.root / "test/Lib.csproj"
        self.source = {
            self.a: project(self.a),
            self.b: project(self.b, ["../src/Lib.csproj"], "2"),
        }

    def test_same_names_and_distinct_versions(self):
        data = model(self.s, self.source)
        self.assertNotIn(str(self.root), json.dumps(data))
        a, b = data["projects"]
        self.assertNotEqual(a["name"], b["name"])
        self.assertEqual(b["refs"], [a["id"]])
        self.assertEqual(data["shared"], 1)
        self.assertEqual([r["packages"][0]["version"] for r in [a, b]], ["1", "2"])

    def test_missing_project_stays_in_map(self):
        self.source[self.a] = None
        data = model(self.s, self.source)
        self.assertEqual(data["edges"], 1)
        self.assertFalse(data["projects"][0]["available"])
        self.assertEqual(data["shared"], 0)

    def test_do_not_open_paths_outside_solution(self):
        for path in [
            "/root/x.csproj",
            r"C:\User\x.csproj",
            "../outside.csproj",
            "a.txt",
        ]:
            with self.assertRaises(ValueError):
                inside(self.root, path)
        self.assertEqual(inside(self.root, r"src\Lib.csproj"), self.a)

    def test_unlisted_references_never_create_solution_nodes(self):
        self.source[self.a] = project(self.a, ["../../secret/Lib.csproj"])
        data = model(self.s, self.source)
        self.assertEqual(len(data["projects"]), 2)
        self.assertEqual(data["projects"][0]["external"], 1)
        self.assertNotIn("secret", json.dumps(data))

    def test_cycle_and_large_solution_use_list(self):
        self.source[self.a] = project(self.a, ["../test/Lib.csproj"])
        self.assertIsNone(plan(model(self.s, self.source)))
        entries = {self.root / f"{i}.csproj": None for i in range(9)}
        self.assertIsNone(plan(model(self.s, entries)))

    def test_unknown_renderer_keeps_list(self):
        with patch("shutil.which", return_value=None):
            self.assertIsNone(render(model(self.s, self.source)))

    def test_executable_markup_is_never_rendered(self):
        file = self.root / "<script>.csproj"
        self.assertIsNone(plan(model(self.s, {file: project(file)})))
