"""Diagnostico de formato de registros. Muestra estructura (claves, tipos, fechas), nunca contenido."""
from collections import Counter

from . import common as c
from .logs import _PROGRAM
from .i18n import _


def _shape(command):
    if not isinstance(command, str) or not command.strip():
        return "<%s>" % type(command).__name__
    first = command.split()[0]
    if _PROGRAM.match(first):
        return first
    if first[0] == "$":
        return "<$variable>"
    if first[0] in "\"'":
        return _("<ruta entre comillas>")
    return _("<empieza por %r>") % first[0]


def report(limit=5):
    files = []
    for base in c.claude_dirs():
        root = base / "projects"
        if root.is_dir():
            files.extend(root.rglob("*.jsonl"))
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    out = [_("DIAGNÓSTICO (solo estructura, sin contenido). Ficheros de Claude: %d") % len(files)]
    stats = Counter()
    for index, path in enumerate(files[:limit], 1):
        kinds, msg_keys, usage_keys, tools, inputs, shapes, stamps = (Counter() for _unused in range(7))
        dates, no_usage = [], 0
        for item in c.jsonl(path, stats):
            kinds[str(item.get("type"))] += 1
            stamps["%s:%s" % (item.get("type"), type(item.get("timestamp")).__name__)] += 1
            when = c.parse_time(item.get("timestamp"))
            if when:
                dates.append(when)
            message = c.as_dict(item.get("message"))
            if item.get("type") == "assistant":
                msg_keys.update(message.keys())
                usage = message.get("usage")
                if isinstance(usage, dict):
                    usage_keys.update(k + ":" + type(v).__name__ for k, v in usage.items())
                else:
                    no_usage += 1
            content = message.get("content")
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    name = str(block.get("name"))
                    tools[name] += 1
                    args = c.as_dict(block.get("input"))
                    inputs.update(name + "." + k for k in args)
                    if name in ("Bash", "PowerShell"):
                        shapes[name + ": " + _shape(args.get("command"))] += 1
        span = "%s .. %s" % (min(dates).isoformat()[:16], max(dates).isoformat()[:16]) if dates else _("sin fechas")
        out.append("")
        out.append(_("Fichero %d: %d KB, fechas %s") % (index, path.stat().st_size // 1024, span))
        out.append(_("  tipos de registro: %s") % dict(kinds))
        out.append(_("  tipo de fecha por registro: %s") % dict(stamps))
        out.append(_("  claves de message (assistant): %s") % sorted(msg_keys))
        out.append(_("  claves de usage: %s (assistant sin usage: %d)") % (sorted(usage_keys), no_usage))
        out.append(_("  herramientas: %s") % dict(tools.most_common(15)))
        out.append(_("  argumentos: %s") % sorted(inputs))
        out.append(_("  inicio de comandos: %s") % dict(shapes.most_common(15)))
    out.append(_("Líneas ilegibles: %d") % stats["bad_lines"])
    return "\n".join(c.clean(line, 3000) for line in out) + "\n"
