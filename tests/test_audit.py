import json
import unittest

from helpers import Sandbox, write
from tasatokens import audit, logs


class AuditTest(Sandbox):
    def report(self):
        return audit.report(logs.load(), self.project, 14)

    def test_instructions_imports_and_duplicates(self):
        rule = "Ejecuta siempre las pruebas antes de dar un cambio por terminado."
        write(self.project / "CLAUDE.md", "@docs/extra.md\n" + rule + "\n" + "línea\n" * 250)
        write(self.project / "docs" / "extra.md", rule + "\n")
        write(self.claude / "rules" / "solo.md", "---\npaths: src/**\n---\nregla\n")
        files = [p.name for p, _ in audit.claude_instructions(self.project)]
        self.assertEqual(sorted(files), ["CLAUDE.md", "extra.md"])
        text = self.report()
        self.assertIn("recomendado: menos de 200", text)
        self.assertIn("líneas repetidas", text)

    def test_codex_limit(self):
        write(self.project / "AGENTS.md", "a" * 40000)
        self.assertIn("superan 32 KiB", self.report())

    def test_mcp_names_without_secrets(self):
        write(self.project / ".mcp.json", json.dumps(
            {"mcpServers": {"docs": {"env": {"KEY": "SECRETO-1"}}}}))
        write(self.codex / "config.toml",
              '[mcp_servers.fichas]\ncommand = "x"\n[mcp_servers.fichas.env]\nKEY = "SECRETO-2"\n'
              '[analytics]\nenabled = false\n')
        text = self.report()
        self.assertIn("docs", text)
        self.assertIn("fichas", text)
        self.assertNotIn("SECRETO", text)
        self.assertIn("[ok] Codex: analítica desactivada", text)

    def test_privacy_flags(self):
        write(self.claude / "settings.json", json.dumps({"env": {"CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}}))
        checks = dict(audit.privacy())
        self.assertTrue(all(v for k, v in checks.items() if k.startswith("Claude")))

    def test_skill_cost(self):
        write(self.claude / "skills" / "larga" / "SKILL.md",
              "---\nname: larga\ndescription: Hace cosas\n---\n" + "x" * 30000)
        self.assertIn("la skill 'larga'", self.report())

    def test_hostile_names_are_neutralised(self):
        write(self.project / ".mcp.json", json.dumps({"mcpServers": {"a\u001b]0;x\u0007": {}}}))
        text = self.report()
        self.assertNotIn("\u001b", text)
        self.assertNotIn("\u0007", text)


if __name__ == "__main__":
    unittest.main()
