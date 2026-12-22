import os
import unittest

import fixtures
from helpers import Sandbox
from tasatokens import advise, cli, logs

SHOW = os.environ.get("TASATOKENS_SHOW")


class ReportTest(Sandbox):
    def setUp(self):
        super().setUp()
        fixtures.build(self)

    def report(self):
        text = advise.report(logs.load(), self.project, 30)
        if SHOW:
            print(text)
        return text

    def test_detects_tools_and_recommends(self):
        text = self.report()
        self.assertIn("8 sesiones", text)
        self.assertIn("- RTK [salidas] (Claude (hook PreToolUse))", text)
        self.assertIn("Actúa por hook o proxy", text)
        self.assertIn("- Serena [código] (Claude (MCP))", text)
        self.assertIn("Instalada pero sin uso", text)
        self.assertIn("- ccstatusline [medición]", text)
        for title in ("/clear", "Recorta CLAUDE.md", "Usa subagentes", "tests y compilaciones",
                      "salidas enormes", "Quita Serena", "docker compose"):
            self.assertIn(title, text)
        self.assertNotIn("Desactiva servidores MCP", text)  # Serena no se recomienda dos veces
        self.assertNotIn("xxxx", text)

    def test_compare(self):
        from tasatokens import compare
        data = logs.load()
        middle = (fixtures.DAY - fixtures.timedelta(days=11)).strftime("%Y-%m-%d")
        text = compare.by_date(data, middle)
        self.assertIn("contexto medio por petición", text)
        self.assertIn("menos de 5 sesiones", text)
        self.assertIn("sesión-00", compare.by_sessions(data, "sesión-00", "sesión-01") + "sesión-00")
        self.assertIn("No hay ninguna", compare.by_sessions(data, "zzz", "sesión-01"))

    def test_cli_default_is_report(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as out:
            cli.main(["--project", str(self.project)])
        self.assertIn("RECOMENDACIONES", out.getvalue())

    def test_json_matches_text_report(self):
        import contextlib
        import io
        import json
        with contextlib.redirect_stdout(io.StringIO()) as out:
            cli.main(["--json", "--project", str(self.project)])
        result = json.loads(out.getvalue())
        self.assertEqual(result["profile"]["sessions"], 8)
        self.assertIn("rtk", [t["id"] for t in result["tools"]])
        titles = [r["title"] for r in result["recommendations"]]
        text = self.report()
        for title in titles:
            self.assertIn(title, text)
        self.assertNotIn(str(self.project), out.getvalue())  # sin rutas completas



class CliTest(unittest.TestCase):
    def test_options_are_plain_ascii(self):
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit):
            cli.main(["--version"])
        self.assertTrue(out.getvalue().strip())
        for action in cli.parser()._actions:
            for option in action.option_strings:
                self.assertTrue(option.isascii(), option)


if __name__ == "__main__":
    unittest.main()
