"""Genera un entorno inventado y realista para probar el informe completo."""
import json
from datetime import datetime, timedelta, timezone

from helpers import lines, write

DAY = datetime.now(timezone.utc).replace(hour=9, minute=0, second=0, microsecond=0)


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def claude_session(root, sid, start, steps, project="C:\\Users\\x\\Proyectos\\app", entry=25_000, grow=16_000):
    items, ctx, t = [], entry, start
    for i, (name, command, chars) in enumerate(steps):
        t += timedelta(minutes=2)
        args = {"command": command} if command else {"file_path": "/src/f%d.py" % (i % 4)}
        items.append({"type": "assistant", "timestamp": stamp(t), "sessionId": sid, "requestId": "%s-%d" % (sid, i),
                      "cwd": project, "message": {"id": "%s-m%d" % (sid, i), "model": "claude-sonnet-5-5",
                      "content": [{"type": "tool_use", "id": "%s-t%d" % (sid, i), "name": name, "input": args}],
                      "usage": {"input_tokens": 2, "cache_creation_input_tokens": 1500, "cache_read_input_tokens": ctx,
                                "output_tokens": 900, "cache_creation": {"ephemeral_1h_input_tokens": 1500}}}})
        items.append({"type": "user", "timestamp": stamp(t), "sessionId": sid, "message": {"content": [
            {"type": "tool_result", "tool_use_id": "%s-t%d" % (sid, i), "content": "x" * chars}]}})
        ctx += grow
    lines(root / "projects" / "app" / ("%s.jsonl" % sid), items)


def build(sandbox):
    work = [("Bash", "cd /srv/app && npm test", 30_000), ("Read", None, 8_000), ("Grep", None, 3_000),
            ("Bash", "cd /srv/app && docker compose logs api", 40_000), ("Read", None, 8_000)] * 6
    for n in range(8):
        claude_session(sandbox.claude, "sesión-%02d" % n, DAY - timedelta(days=20 - n * 2), work)
    write(sandbox.project / "CLAUDE.md", "Regla de ejemplo para el proyecto.\n" * 400)
    write(sandbox.project / ".mcp.json", json.dumps({"mcpServers": {"serena": {"command": "uvx"}}}))
    write(sandbox.claude / "settings.json", json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
        {"type": "command", "command": "rtk hook claude"}]}]}, "statusLine": {"command": "npx ccstatusline"}}))
