import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
NOW = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def lines(path, items):
    write(path, "".join(json.dumps(i) + "\n" for i in items))


class Sandbox(unittest.TestCase):
    """Carpeta personal inventada: las pruebas nunca leen tus registros reales."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.claude = self.home / ".claude"
        self.codex = self.home / ".codex"
        self.project = self.home / "repo"
        (self.project / ".git").mkdir(parents=True)
        env = {"LANG": "es_ES.UTF-8", "HOME": str(self.home), "USERPROFILE": str(self.home),
               "CLAUDE_CONFIG_DIR": str(self.claude), "CODEX_HOME": str(self.codex)}
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        from tasatokens import i18n
        i18n.set_lang("es")
        home = mock.patch.object(Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)
