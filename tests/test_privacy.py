"""Comprueba las promesas del README: sin red, sin procesos externos, sin escrituras."""
import ast
import contextlib
import io
import socket
import unittest
from unittest import mock

from helpers import NOW, ROOT, Sandbox, lines, write
from tasatokens import cli

ALLOWED = {"compression", "locale", "statistics", "argparse", "collections", "dataclasses", "datetime", "json", "os", "pathlib",
           "re", "sys", "tomllib", "tasatokens"}
WRITES = {"write_text", "write_bytes", "unlink", "mkdir", "replace"}
WRITERS = set()  # tasatokens no escribe nada
FORBIDDEN_CALLS = {"rmdir", "rename", "remove", "makedirs", "rmtree", "system", "popen",
                   "startfile", "eval", "exec", "__import__", "urlopen", "connect"}


class SourceTest(unittest.TestCase):
    def test_only_allowed_imports_and_no_writes(self):
        for path in (ROOT / "tasatokens").glob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Import):
                    for name in node.names:
                        self.assertIn(name.name.split(".")[0], ALLOWED, path.name)
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    self.assertIn(node.module.split(".")[0], ALLOWED, path.name)
                elif isinstance(node, ast.Call):
                    func = node.func
                    name = getattr(func, "attr", getattr(func, "id", ""))
                    if name == "replace" and not (isinstance(func, ast.Attribute)
                                                  and getattr(func.value, "id", "") == "os"):
                        name = "str.replace"  # no escribe nada
                    self.assertNotIn(name, FORBIDDEN_CALLS, "%s: %s" % (path.name, name))
                    if path.name not in WRITERS:
                        self.assertNotIn(name, WRITES, "%s: %s" % (path.name, name))
                    if name == "open":
                        modes = [a.value for a in node.args[1:2] if isinstance(a, ast.Constant)]
                        self.assertTrue(all(m in ("r", "rb", "rt") for m in modes), path.name)  # "rt": lectura de .zst


class RuntimeTest(Sandbox):
    def snapshot(self):
        return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in self.home.rglob("*")}

    def test_commands_touch_nothing(self):
        lines(self.claude / "projects" / "p" / "s.jsonl", [{"type": "user", "timestamp": NOW}])
        write(self.project / "CLAUDE.md", "hola")
        before = self.snapshot()
        with mock.patch.object(socket, "socket", side_effect=AssertionError("red")), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["usage"]), 0)
            self.assertEqual(cli.main(["audit", "--project", str(self.project)]), 0)
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
