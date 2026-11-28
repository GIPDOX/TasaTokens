import unittest
from datetime import datetime, timedelta, timezone

from tasatokens import analyze
from tasatokens.logs import Data, Output, Request

T0 = datetime(2026, 11, 1, tzinfo=timezone.utc)


def session(data, key, contexts, outputs=(), sub=False, start=T0):
    s = data.session("claude", key, "p", sub)
    for i, ctx in enumerate(contexts):
        r = Request("claude", key, "p", "m", start + timedelta(minutes=i), read=ctx, out=10)
        s.requests.append(r)
        data.requests.append(r)
    s.outputs.extend(outputs)
    return s


class CategoryTest(unittest.TestCase):
    def test_categories(self):
        cases = {("Bash", "npm test"): "tests", ("Bash", "git diff"): "git", ("Read", ""): "lectura",
                 ("Grep", ""): "busqueda", ("Bash", "docker compose"): "logs", ("mcp__x__y", ""): "mcp",
                 ("Task", ""): "agentes", ("PowerShell", "Get-Content"): "lectura", ("Bash", "ffmpeg"): "otros"}
        for (name, program), expected in cases.items():
            self.assertEqual(analyze.category(Output(name, program, 1)), expected, (name, program))


class ProfileTest(unittest.TestCase):
    def test_carried_cost_and_shares(self):
        data = Data()
        session(data, "a", [10_000] * 10, [Output("Bash", "npm test", 4000, carried=9)])
        p = analyze.build(data, 7)
        tests = p.by_category["tests"]
        self.assertEqual(tests["tokens"], 1000)
        self.assertAlmostEqual(tests["cost"], 1000 * analyze.W_5M + 1000 * 9 * analyze.W_READ)
        self.assertAlmostEqual(sum(p.share(v) for v in p.cost.values()), 100.0)

    def test_clear_saves_only_in_long_sessions(self):
        data = Data()
        session(data, "corta", [20_000, 30_000, 40_000])
        p = analyze.build(data, 7)
        self.assertEqual(p.clear[100_000]["cost"], 0)
        data = Data()
        session(data, "larga", [20_000 + 20_000 * i for i in range(20)])
        p = analyze.build(data, 7)
        self.assertGreater(p.clear[100_000]["cost"], 0)
        self.assertGreaterEqual(p.clear[100_000]["clears"], 1)

    def test_subagents_and_repeated_commands(self):
        data = Data()
        for i in range(5):
            session(data, "s%d" % i, [1000, 2000],
                    [Output("Bash", "docker compose", 10), Output("Bash", "docker compose", 10),
                     Output("Bash", "ls", 10), Output("Bash", "ls", 10)])
        session(data, "sub", [500], sub=True)
        p = analyze.build(data, 7)
        self.assertEqual((p.sessions, p.subagent_sessions), (5, 1))
        self.assertEqual(p.repeated, [("docker compose", 5)])

    def test_replies_carried_until_compaction(self):
        data = Data()
        s = session(data, "a", [1000] * 5)      # cada petición escribe 10 tokens de salida
        p = analyze.build(data, 7)
        carried = 10 * (4 + 3 + 2 + 1 + 0)
        self.assertAlmostEqual(p.replies_cost, 50 * p.write_weight + carried * analyze.W_READ)
        s.compact_at.append(2)                  # compactar tras la segunda petición corta el arrastre
        p = analyze.build(data, 7)
        carried = 10 * (1 + 0 + 2 + 1 + 0)
        self.assertAlmostEqual(p.replies_cost, 50 * p.write_weight + carried * analyze.W_READ)

    def test_empty(self):
        self.assertEqual(analyze.build(Data(), 7).total, 0)


if __name__ == "__main__":
    unittest.main()
