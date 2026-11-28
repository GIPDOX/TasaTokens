import ast
import os
import re
import unittest
from unittest import mock

import fixtures
from helpers import ROOT, Sandbox
from tasatokens import advise, cli, i18n, logs
from tasatokens.catalog import TOOLS
from tasatokens.i18n_en import EN

SPEC = re.compile(r"%[-+#0-9.]*[sdrf%]")
MODULES = sorted((ROOT / "tasatokens").glob("*.py"))


def marked():
    for path in MODULES:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("_", "N_") and node.args:
                arg = node.args[0]
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    yield path.name, arg.value


class TranslationTest(unittest.TestCase):
    def test_every_text_has_english(self):
        missing = [(f, t) for f, t in marked() if t not in EN]
        missing += [("catalog.py", t.evidence) for t in TOOLS if t.evidence not in EN]
        self.assertEqual(missing, [])

    def test_placeholders_match(self):
        evidence = {t.evidence for t in TOOLS}
        for spanish, english in EN.items():
            if spanish not in evidence:
                self.assertEqual(SPEC.findall(spanish), SPEC.findall(english), spanish)

    def test_nothing_shadows_the_translation_function(self):
        for path in MODULES:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.Name) and node.id == "_" and isinstance(node.ctx, ast.Store):
                    self.fail("%s:%d asigna a _" % (path.name, node.lineno))

    def test_language_detection(self):
        for env, expected in (({"LANG": "es_ES.UTF-8"}, "es"), ({"LC_ALL": "en_US.UTF-8"}, "en"),
                              ({"LANG": "fr_FR.UTF-8"}, "en")):
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual(i18n.detect(), expected)


class EnglishReportTest(Sandbox):
    def tearDown(self):
        i18n.set_lang("es")

    def test_english_report_has_no_spanish(self):
        fixtures.build(self)
        i18n.set_lang("en")
        text = advise.report(logs.load(), self.project, 30)
        self.assertIn("RECOMMENDATIONS", text)
        self.assertIn("Remove Serena if you do not need it", text)
        for word in ("petición", "sesión", "herramientas", "Recorta", "veces", "techo", "Cómo", "más"):
            self.assertNotIn(word, text)

    def test_lang_option_anywhere(self):
        import contextlib
        import io
        fixtures.build(self)
        for argv in (["--lang", "en", "--project", str(self.project)],
                     ["report", "--lang=en", "--project", str(self.project)]):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                cli.main(argv)
            self.assertIn("YOUR PROFILE", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            cli.main(["--lang", "es", "--project", str(self.project)])
        self.assertIn("TU PERFIL", out.getvalue())


if __name__ == "__main__":
    unittest.main()
