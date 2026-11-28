"""Detecta herramientas de ahorro instaladas y valora si estan sirviendo."""
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from . import audit, analyze
from . import common as c
from .catalog import TOOLS
from .i18n import _


LOG = "registros"   # origen interno: lo que solo aparece en los registros


def _hooks(data, source, found):
    for event, groups in c.as_dict(data.get("hooks")).items():
        for group in groups if isinstance(groups, list) else []:
            for hook in c.as_dict(group).get("hooks", []) or []:
                hook = c.as_dict(hook)
                args = hook.get("args") if isinstance(hook.get("args"), list) else []
                text = " ".join([str(hook.get("command", ""))] + [str(a) for a in args])
                found.append((source + _(" (hook ") + str(event) + ")", text))


def evidence(project, data):
    """Lista de (origen, texto). El texto solo se usa para buscar nombres; no se muestra."""
    found = []
    project = Path(project).resolve()
    settings = []
    for base in c.claude_dirs():
        settings += [base / "settings.json", base / "settings.local.json"]
    settings += [project / ".claude" / "settings.json", project / ".claude" / "settings.local.json"]
    for path in settings:
        conf = c.read_json(path)
        _hooks(conf, "Claude", found)
        status = c.as_dict(conf.get("statusLine")).get("command")
        if status:
            found.append((_("Claude (barra de estado)"), str(status)))
        for name in c.as_dict(conf.get("enabledPlugins")):
            found.append((_("Claude (plugin)"), name))
        base_url = c.as_dict(conf.get("env")).get("ANTHROPIC_BASE_URL")
        if base_url:
            found.append((_("Claude (proxy)"), str(base_url)))
    if os.environ.get("ANTHROPIC_BASE_URL"):
        found.append((_("Claude (proxy)"), os.environ["ANTHROPIC_BASE_URL"]))
    for base in c.claude_dirs():
        for name in c.as_dict(c.read_json(base / "plugins" / "installed_plugins.json").get("plugins")):
            found.append((_("Claude (plugin)"), name))
    for name in audit.claude_mcp(project):
        found.append((_("Claude (MCP)"), name))
    for name in audit.codex_mcp(project):
        found.append((_("Codex (MCP)"), name))
    _hooks(c.read_json(c.codex_dir() / "hooks.json"), "Codex", found)
    skill_dirs = [d / "skills" for d in c.claude_dirs()] + [project / ".claude" / "skills",
                  c.codex_dir() / "skills", project / ".agents" / "skills", c.home() / ".agents" / "skills"]
    for folder in skill_dirs:
        if folder.is_dir():
            for path in folder.glob("*/SKILL.md"):
                found.append(("skill", path.parent.name))
    for (tool, key), count in data.signals.items():
        found.append((LOG, key))
    return found


@dataclass
class Finding:
    tool: object
    sources: list = field(default_factory=list)
    uses: int = 0
    first_seen: object = None
    before: tuple = None    # (sesiones, contexto medio por petición, coste por petición)
    after: tuple = None
    verdict: str = ""
    ceiling: float = None   # % del total ponderado


def _period(sessions, keep):
    chosen = [s for s in sessions if keep(s)]
    requests = [r for s in chosen for r in s.requests]
    if not requests:
        return (0, 0, 0)
    cost = sum(sum(analyze.weighted(r).values()) for r in requests)
    return (len(chosen), sum(r.context for r in requests) / len(requests), cost / len(requests))


def ceiling(tool, profile):
    if not tool.targets or not profile.total:
        return None
    if tool.targets == ("grandes",):
        return profile.share(profile.big_outputs.get("cost", 0))
    return profile.share(sum(profile.by_category.get(t, {}).get("cost", 0) for t in tool.targets))


def assess(project, data, profile):
    found = evidence(project, data)
    main = [s for s in data.sessions.values() if not s.subagent]
    results = []
    for tool in TOOLS:
        sources = sorted({src for src, text in found if tool.matches(text) and src != LOG})
        signals = [(k, n) for (t, k), n in data.signals.items() if tool.matches(k)]
        if not sources and not signals:
            continue
        f = Finding(tool, sources or [_("solo en registros")], sum(n for _unused, n in signals))
        dates = [data.first_seen[(t, k)] for (t, k) in data.first_seen if tool.matches(k)]
        f.first_seen = min(dates) if dates else None
        f.ceiling = ceiling(tool, profile)
        if f.first_seen:
            f.before = _period(main, lambda s: s.start < f.first_seen)
            f.after = _period(main, lambda s: s.start >= f.first_seen)
        f.verdict = verdict(f)
        results.append(f)
    return results


def verdict(f):
    t = f.tool
    if t.kind == "medicion":
        return _("Medición: no gasta contexto. Útil para vigilar, no ahorra por sí sola.")
    parts = []
    if f.uses == 0 and not t.hidden:
        parts.append(_("Instalada pero sin uso en el periodo. Si es un MCP, plugin o skill, ocupa contexto en "
                     "cada sesión sin aportar: prueba a desactivarla y compara."))
    elif f.uses:
        parts.append(_("Usada %d veces en el periodo.") % f.uses)
    else:
        parts.append(_("Actúa por hook o proxy: su uso no se ve en los registros."))
    if f.ceiling is not None:
        parts.append(_("Lo que puede tocar pesa como mucho un %.1f %% de tu consumo.") % f.ceiling)
    if f.before and f.after:
        (nb, cb, _unused), (na, ca, _unused) = f.before, f.after
        if nb >= 5 and na >= 5:
            change = 100.0 * (ca - cb) / cb if cb else 0
            parts.append(_("Contexto medio por petición: %s antes, %s después (%+.0f %%; indicio, no prueba: "
                         "las tareas cambian).") % (_k(cb), _k(ca), change))
        else:
            parts.append(_("Pocas sesiones antes y después para comparar (%d y %d).") % (nb, na))
    return " ".join(parts)


def _k(value):
    return "%.0fk" % (value / 1000)
