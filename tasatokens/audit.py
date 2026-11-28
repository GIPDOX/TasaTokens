"""Auditoria de solo lectura: qué ocupa contexto y que se puede quitar sin perder nada."""
import os
import re
from pathlib import Path

from . import common as c
from .usage import fmt
from .i18n import _, N_

MAX_LINES = 200                 # recomendación oficial para CLAUDE.md
CODEX_DOC_LIMIT = 32 * 1024     # limite por defecto de AGENTS.md (project_doc_max_bytes)
_IMPORT = re.compile(r"(?<![\w`])@([^\s`'\"<>()]+)")


def project_chain(project):
    """Carpetas desde la raiz del repositorio (con .git) hasta la carpeta indicada."""
    chain = [project] + list(project.parents)
    for index, folder in enumerate(chain):
        if (folder / ".git").exists():
            return list(reversed(chain[: index + 1]))
    return [project]


def _imports(text):
    text = re.sub(r"```.*?```|`[^`\n]*`", "", text, flags=re.S)
    return _IMPORT.findall(text)


def claude_instructions(project):
    found, seen = [], set()

    def add(path, depth=0):
        try:
            real = path.resolve()
        except (OSError, RuntimeError):
            return
        if real in seen or depth > 5 or not path.is_file():
            return
        seen.add(real)
        text = c.read_text(path)
        if text is None:
            return
        found.append((path, text))
        for ref in _imports(text):
            target = Path(os.path.expanduser(ref))
            if not target.is_absolute():
                target = path.parent / target
            if target.suffix.lower() in (".md", ".txt"):
                add(target, depth + 1)

    for base in c.claude_dirs():
        add(base / "CLAUDE.md")
        _rules(base / "rules", add)
    for folder in reversed([project] + list(project.parents)):
        for name in ("CLAUDE.md", "CLAUDE.local.md", os.path.join(".claude", "CLAUDE.md")):
            add(folder / name)
    _rules(project / ".claude" / "rules", add)
    return found


def _rules(folder, add):
    if folder.is_dir():
        for path in sorted(folder.rglob("*.md")):
            text = c.read_text(path) or ""
            front = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
            if not (front and re.search(r"^paths\s*:", front.group(1), re.M)):
                add(path)  # las reglas con `paths` solo se cargan cuando hace falta


def codex_instructions(project):
    found = []
    for folder in [c.codex_dir()] + project_chain(project):
        for name in ("AGENTS.override.md", "AGENTS.md"):
            text = c.read_text(folder / name) if (folder / name).is_file() else None
            if text and text.strip():
                found.append((folder / name, text))
                break
    return found


def duplicated_lines(files):
    where = {}
    for path, text in files:
        for line in text.splitlines():
            key = line.strip()
            if len(key) >= 40 and not key.startswith(("|", "```", "<!--")):
                where.setdefault(key, []).append(path.name)
    extra = [(len(k) * (len(v) - 1), v) for k, v in where.items() if len(v) > 1]
    return len(extra), sum(size for size, _unused in extra)


def claude_mcp(project):
    servers = {}
    configs = [c.home() / ".claude.json"] + [d / ".claude.json" for d in c.claude_dirs()]
    for path in configs:
        data = c.read_json(path)
        for name in c.as_dict(data.get("mcpServers")):
            servers[name] = N_("usuario")
        for key, value in c.as_dict(data.get("projects")).items():
            if os.path.normcase(os.path.normpath(key)) == os.path.normcase(os.path.normpath(str(project))):
                for name in c.as_dict(c.as_dict(value).get("mcpServers")):
                    servers[name] = N_("local")
    for folder in project_chain(project):
        for name in c.as_dict(c.read_json(folder / ".mcp.json").get("mcpServers")):
            servers[name] = N_("proyecto")
    return servers


def codex_config(path):
    """Devuelve la configuración como diccionario (tomllib si existe, si no lectura simple)."""
    text = c.read_text(path)
    if text is None:
        return {}
    try:
        import tomllib
    except ImportError:
        result, table = {}, []
        for line in text.splitlines():
            header = re.match(r"^\s*\[([^\[\]]+)\]\s*(?:#.*)?$", line)
            if header:
                table = [p.strip().strip("\"'") for p in header.group(1).split(".")]
                node = result
                for part in table:
                    node = node.setdefault(part, {})
                continue
            pair = re.match(r"^\s*([\w-]+)\s*=\s*(true|false|\"[^\"]*\")\s*(?:#.*)?$", line)
            if pair:
                node = result
                for part in table:
                    node = node.setdefault(part, {})
                raw = pair.group(2)
                node[pair.group(1)] = raw == "true" if raw in ("true", "false") else raw.strip('"')
        return result
    try:
        return tomllib.loads(text)
    except ValueError:
        return {}


def codex_mcp(project):
    servers = {}
    sources = [(c.codex_dir() / "config.toml", N_("usuario"))]
    sources += [(f / ".codex" / "config.toml", N_("proyecto")) for f in project_chain(project)]
    for path, scope in sources:
        for name, value in c.as_dict(codex_config(path).get("mcp_servers")).items():
            if c.as_dict(value).get("enabled", True) is not False:
                servers[name] = scope
    return servers


def skills(folders):
    found = {}
    for folder in folders:
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*/SKILL.md")):
            text = c.read_text(path) or ""
            front = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
            meta = front.group(1) if front else ""
            desc = re.search(r"^description\s*:(.*?)(?=^\S[^\n]*:|\Z)", meta, re.M | re.S)
            name = re.search(r"^name\s*:\s*[\"']?([^\"'\n]+)", meta, re.M)
            found[path.parent.name] = {
                "names": {path.parent.name, name.group(1).strip() if name else path.parent.name},
                "start": c.estimate_tokens(len(desc.group(1).strip()) if desc else 0),
                "body": c.estimate_tokens(len(text)),
            }
    return found


def privacy():
    """Comprueba ajustes de privacidad. Solo mira si estan activos; no muestra valores."""
    env = dict(os.environ)
    settings = {}
    for base in c.claude_dirs():
        data = c.read_json(base / "settings.json")
        env.update({k: str(v) for k, v in c.as_dict(data.get("env")).items()})
        settings.update(data)

    def on(name):
        return env.get(name, "").strip().lower() not in ("", "0", "false", "no")

    every = on("CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC")
    checks = [
        (_("Claude: métricas desactivadas"), every or on("DISABLE_TELEMETRY")),
        (_("Claude: informes de error desactivados"), every or on("DISABLE_ERROR_REPORTING")),
        (_("Claude: /feedback desactivado"), every or on("DISABLE_FEEDBACK_COMMAND")),
        (_("Claude: encuestas desactivadas"), every or on("DISABLE_TELEMETRY") or on("CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY")),
    ]
    config = codex_config(c.codex_dir() / "config.toml")
    for label, table in ((_("Codex: analítica desactivada"), "analytics"), (_("Codex: /feedback desactivado"), "feedback")):
        checks.append((label, c.as_dict(config.get(table)).get("enabled") is False))
    return checks


def report(data, project, days):
    project = Path(project).resolve()
    out, actions = [], []
    has = {t: data.stats[t + "_files"] > 0 for t in ("claude", "codex")}
    out.append(_("AUDITORÍA de '%s' (últimos %d días). No se ha modificado nada.") % (c.clean(project.name), days))
    out.append(_("Las cifras con ~ son estimaciones (4 caracteres por token)."))

    out.append(_("\n1. Instrucciones que se cargan al empezar"))
    for tool, files in (("claude", claude_instructions(project)), ("codex", codex_instructions(project))):
        total = sum(len(t) for _unused, t in files)
        out.append(_("  %s: %d ficheros, ~%s tokens") % (tool, len(files), fmt(c.estimate_tokens(total))))
        for path, text in sorted(files, key=lambda f: -len(f[1])):
            lines = len(text.splitlines())
            out.append(_("    %6s  %5d líneas  %s") % (fmt(c.estimate_tokens(len(text))), lines,
                                                    c.clean(c.folder_name(str(path.parent)) + "/" + path.name)))
            if tool == "claude" and lines > MAX_LINES:
                actions.append((c.estimate_tokens(len(text)), _("%s tiene %d líneas (recomendado: menos de %d). Mueve lo específico a skills.") % (c.clean(path.name), lines, MAX_LINES)))
        count, chars = duplicated_lines(files)
        if count:
            actions.append((c.estimate_tokens(chars), _("%s: %d líneas repetidas entre o dentro de sus instrucciones (~%s tokens).") % (tool, count, fmt(c.estimate_tokens(chars)))))
        project_bytes = sum(len(t.encode("utf-8")) for p, t in files if c.codex_dir() not in p.parents)
        if tool == "codex" and project_bytes > CODEX_DOC_LIMIT:
            actions.append((10**9, _("Los AGENTS.md del proyecto superan 32 KiB: con el límite por defecto Codex puede cortar parte (se pierde información).")))

    out.append(_("\n2. Servidores MCP configurados"))
    for tool, servers in (("claude", claude_mcp(project)), ("codex", codex_mcp(project))):
        used = {s for t, s in data.mcp_used if t == tool}
        used |= {re.sub(r"[^A-Za-z0-9_-]", "_", s) for s in used}
        if not servers:
            out.append(_("  %s: ninguno en los ficheros revisados") % tool)
        for name, scope in sorted(servers.items()):
            active = name in used or re.sub(r"[^A-Za-z0-9_-]", "_", name) in used
            idle = has[tool] and not active
            state = _("usado") if active else (_("sin uso") if has[tool] else _("sin datos"))
            out.append("  %-6s %-30s %-9s %s" % (tool, c.clean(name, 30), _(scope), state))
            if idle:
                actions.append((200, _("%s: desactiva el servidor MCP '%s' si no lo necesitas.") % (tool, c.clean(name, 30))))
    out.append(_("  (No incluye los servidores que aportan los plugins.)"))

    out.append(_("\n3. Skills personales y del proyecto"))
    sets = (("claude", [d / "skills" for d in c.claude_dirs()] + [project / ".claude" / "skills"]),
            ("codex", [c.codex_dir() / "skills", project / ".agents" / "skills", c.home() / ".agents" / "skills"]))
    for tool, folders in sets:
        found = skills(folders)
        used = {s for t, s in data.skills_used if t == tool}
        idle = [n for n, s in found.items() if has[tool] and not (s["names"] & used)]
        start = sum(s["start"] for s in found.values())
        out.append(_("  %s: %d skills, ~%s tokens en descripciones, %d sin uso detectado") % (tool, len(found), fmt(start), len(idle)))
        if idle:
            cost = sum(found[n]["start"] for n in idle)
            names = ", ".join(c.clean(n, 30) for n in sorted(idle)[:8])
            actions.append((cost, _("%s: revisa skills sin uso detectado (~%s tokens al arrancar): %s") % (tool, fmt(cost), names)))
        for name, s in found.items():
            if s["body"] > 5000:
                actions.append((s["body"], _("%s: la skill '%s' ocupa ~%s tokens cada vez que se invoca.") % (tool, c.clean(name, 30), fmt(s["body"]))))

    out.append(_("\n4. Herramientas que más texto devuelven"))
    top = data.output_chars.most_common(10)
    if not top:
        out.append(_("  Sin datos."))
    for label, chars in top:
        out.append(_("  %8s  %5d veces  %s") % ("~" + fmt(c.estimate_tokens(chars)), data.output_calls[label], c.clean(label, 50)))

    out.append(_("\n5. Relecturas del mismo fichero sin edición detectada entre medias (solo Claude)"))
    if not data.rereads:
        out.append(_("  Ninguna detectada."))
    for name, chars in data.reread_chars.most_common(8):
        out.append(_("  %8s  %3d veces  %s") % ("~" + fmt(c.estimate_tokens(chars)), data.rereads[name], c.clean(name, 50)))
    total = sum(data.reread_chars.values())
    if total:
        actions.append((c.estimate_tokens(total), _("Relecturas: ~%s tokens en el periodo (algunas pueden ser legítimas).") % fmt(c.estimate_tokens(total))))

    long_sessions = {(r.tool, r.session) for r in data.requests if r.new + r.write + r.read > 150_000}
    if long_sessions:
        actions.append((50_000, _("%d sesiones superaron 150k tokens de contexto: usa /clear (Claude) o /new (Codex) al cambiar de tarea.") % len(long_sessions)))

    out.append(_("\n6. Privacidad (ver docs/privacidad.md)"))
    for label, ok in privacy():
        out.append("  [%s] %s" % ("ok" if ok else "  ", label))
    out.append(_("  El uso de tus datos para entrenar se ajusta en la web de cada cuenta y aquí no se puede comprobar."))

    out.append(_("\nQUÉ REVISAR (primero lo que más pesa)"))
    if not actions:
        out.append(_("  Nada destacable."))
    for number, (_unused, text) in enumerate(sorted(actions, key=lambda a: -a[0]), 1):
        out.append("  %d. %s" % (number, text))
    return "\n".join(out) + "\n"
