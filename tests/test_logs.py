import unittest
import json

from helpers import NOW, Sandbox, lines
from tasatokens import common, logs, usage

SECRET = "TEXTO-PRIVADO-123"


def assistant(mid, out, content=(), read=1000):
    return {"type": "assistant", "timestamp": NOW, "sessionId": "s1", "requestId": "r" + mid,
            "cwd": "C:\\Empresa\\proyecto", "message": {
                "id": mid, "model": "modelo", "content": list(content),
                "usage": {"input_tokens": 10, "output_tokens": out, "cache_creation_input_tokens": 100,
                          "cache_read_input_tokens": read,
                          "cache_creation": {"ephemeral_1h_input_tokens": 100}}}}


def result(ident, text):
    return {"type": "user", "timestamp": NOW, "sessionId": "s1",
            "message": {"content": [{"type": "tool_result", "tool_use_id": ident, "content": text}]}}


def use(ident, name, **args):
    return {"type": "tool_use", "id": ident, "name": name, "input": args}


class ClaudeTest(Sandbox):
    def load(self, items):
        lines(self.claude / "projects" / "p" / "s1.jsonl", items)
        return logs.load("claude")

    def test_repeated_lines_count_once(self):
        data = self.load([assistant("m1", 5), assistant("m1", 50), assistant("m2", 7)])
        self.assertEqual(len(data.requests), 2)
        self.assertEqual(sum(r.out for r in data.requests), 57)
        self.assertEqual(sum(r.new for r in data.requests), 20)
        self.assertEqual(data.requests[0].project, "proyecto")

    def test_same_response_in_two_files_counts_once(self):
        lines(self.claude / "projects" / "p" / "copia.jsonl", [assistant("m1", 5)])
        self.assertEqual(len(self.load([assistant("m1", 5)]).requests), 1)

    def test_rereads_reset_after_edit(self):
        read = lambda i: assistant("m" + i, 1, [use(i, "Read", file_path="/x/a.py")])
        data = self.load([read("1"), result("1", "x" * 40), read("2"), result("2", "x" * 40),
                          assistant("m3", 1, [use("3", "Edit", file_path="/x/a.py")]),
                          read("4"), result("4", "x" * 40)])
        self.assertEqual(data.rereads["a.py"], 1)
        self.assertEqual(data.reread_chars["a.py"], 40)

    def test_no_content_or_arguments_in_report(self):
        data = self.load([assistant("m1", 1, [use("1", "Bash", command="TOKEN=%s git status" % SECRET),
                                              use("2", "Bash", command="curl -H %s http://x" % SECRET)]),
                          result("1", SECRET), result("2", SECRET)])
        self.assertIn("claude  Bash: curl", data.output_chars)
        self.assertNotIn(SECRET, repr(data) + usage.report(data, "session"))

    def test_broken_lines_are_counted(self):
        path = self.claude / "projects" / "p" / "mal.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text('{roto\n[1]\n', encoding="utf-8")
        self.assertEqual(logs.load("claude").stats["bad_lines"], 1)


def count(total, last):
    keys = ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens")
    return {"type": "event_msg", "timestamp": NOW, "payload": {"type": "token_count", "info": {
        "total_token_usage": dict(zip(keys, total)), "last_token_usage": dict(zip(keys, last))}}}


def meta(ident, **extra):
    return {"type": "session_meta", "timestamp": NOW, "payload": dict(id=ident, cwd="C:\\x\\repo", **extra)}


class CodexTest(Sandbox):
    def rollout(self, name, items):
        lines(self.codex / "sessions" / "2026" / "01" / "01" / ("rollout-%s.jsonl" % name), items)

    def test_cached_is_part_of_input_and_repeats_are_ignored(self):
        event = count((100, 60, 10, 110), (100, 60, 10, 110))
        self.rollout("a", [meta("a"), event, event])
        data = logs.load("codex")
        self.assertEqual(len(data.requests), 1)
        r = data.requests[0]
        self.assertEqual((r.new, r.read, r.out, r.project), (40, 60, 10, "repo"))

    def test_fork_history_not_counted_twice(self):
        old = count((100, 0, 10, 110), (100, 0, 10, 110))
        new = count((300, 100, 30, 330), (200, 100, 20, 220))
        self.rollout("b-padre", [meta("p"), old])
        self.rollout("a-hija", [meta("h", forked_from_id="p"), old, new])
        data = logs.load("codex")
        self.assertEqual(sum(r.new + r.read for r in data.requests), 300)

    def test_compressed_rollouts(self):
        folder = self.codex / "sessions" / "2026" / "01" / "01"
        event = count((100, 60, 10, 110), (100, 60, 10, 110))
        self.rollout("doble", [meta("doble"), event])
        folder.joinpath("rollout-doble.jsonl.zst").write_bytes(b"no se lee: hay copia sin comprimir")
        text = "\n".join(json.dumps(i) for i in [meta("z"), event]) + "\n"
        target = folder / "rollout-z.jsonl.zst"
        if common.zstd_available():
            from compression import zstd
            target.write_bytes(zstd.compress(text.encode("utf-8")))
            data = logs.load("codex")
            self.assertEqual(sorted(r.session for r in data.requests), ["doble", "z"])
            self.assertEqual(data.stats["compressed_skipped"], 0)
        else:
            target.write_bytes(b"\x28\xb5\x2f\xfd")
            data = logs.load("codex")
            self.assertEqual([r.session for r in data.requests], ["doble"])
            self.assertEqual(data.stats["compressed_skipped"], 1)

    def test_tools_mcp_and_skills(self):
        call = {"type": "response_item", "timestamp": NOW, "payload": {
            "type": "function_call", "name": "shell", "call_id": "1",
            "arguments": '{"command": ["powershell.exe", "-Command", "cat C:/u/skills/revisar/SKILL.md"]}'}}
        out = {"type": "response_item", "timestamp": NOW, "payload": {
            "type": "function_call_output", "call_id": "1", "output": "y" * 8}}
        mcp = {"type": "event_msg", "timestamp": NOW, "payload": {
            "type": "mcp_tool_call_end", "invocation": {"server": "docs", "tool": "buscar"}}}
        self.rollout("c", [meta("c"), call, out, mcp])
        data = logs.load("codex")
        self.assertEqual(data.output_chars["codex   shell: cat"], 8)
        self.assertIn(("codex", "docs"), data.mcp_used)
        self.assertIn(("codex", "revisar"), data.skills_used)


class WrittenAndImagesTest(Sandbox):
    def test_written_code_and_images(self):
        image = [{"type": "image", "source": {"type": "base64", "data": "AAAA"}}]
        items = [assistant("m1", 1, [use("1", "Write", file_path="/x/a.py", content="y" * 500)]),
                 result("1", "ok"),
                 assistant("m2", 1, [use("2", "Read", file_path="/x/a.png")]),
                 {"type": "user", "timestamp": NOW, "sessionId": "s1", "message": {"content": [
                     {"type": "tool_result", "tool_use_id": "2", "content": image}]}},
                 assistant("m3", 1)]
        lines(self.claude / "projects" / "p" / "s1.jsonl", items)
        from tasatokens import analyze
        outs = logs.load("claude").sessions[("claude", "s1")].outputs
        cats = [(analyze.category(o), o.chars, o.carried) for o in outs]
        self.assertIn(("escritura", 500, 2), cats)
        self.assertIn(("imagenes", logs.IMAGE_CHARS, 1), cats)


class DiagnoseTest(Sandbox):
    def test_structure_only(self):
        lines(self.claude / "projects" / "p" / "s1.jsonl",
              [assistant("m1", 1, [use("1", "PowerShell", command="$x = '%s'" % SECRET)])])
        from tasatokens import diagnose
        text = diagnose.report()
        self.assertIn("PowerShell: <$variable>", text)
        self.assertIn("output_tokens:int", text)
        self.assertNotIn(SECRET, text)

    def test_codex_structure_only(self):
        folder = self.codex / "sessions" / "2026" / "01" / "01"
        say = {"type": "response_item", "timestamp": NOW, "payload": {"type": "message", "content": SECRET}}
        lines(folder / "rollout-a.jsonl", [meta("a", cli_version="0.200.0"), say,
                                            count((10, 0, 1, 11), (10, 0, 1, 11))])
        from tasatokens import diagnose
        text = diagnose.report()
        self.assertIn("event_msg/token_count", text)
        self.assertIn("0.200.0", text)
        self.assertIn("last_token_usage:", text)
        self.assertNotIn(SECRET, text)


class LabelTest(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(logs.command_label("git diff --stat"), "git diff")
        self.assertEqual(logs.command_label(r'"C:\tools\dotnet.exe" test'), "dotnet test")
        self.assertEqual(logs.command_label("PASSWORD=x run"), "run")
        self.assertEqual(logs.command_label(None), "?")
        self.assertEqual(logs.command_label('$r = Get-Process | Select -First 3'), "Get-Process")
        self.assertEqual(logs.command_label('& "C:\\Program Files\\Tool\\tool.exe" -x'), "tool")
        self.assertEqual(logs.command_label('$env:CI = "1"; npm test'), "npm test")
        self.assertEqual(logs.command_label('$x'), "?")
        self.assertEqual(logs.command_label("cd /srv/app && docker compose logs"), "docker compose")
        self.assertEqual(logs.command_label("cd /srv/app"), "cd")

    def test_numeric_times(self):
        from tasatokens import common
        self.assertEqual(common.parse_time(1795859497372).year, 2026)
        self.assertEqual(common.parse_time(1795859497).year, 2026)


if __name__ == "__main__":
    unittest.main()
