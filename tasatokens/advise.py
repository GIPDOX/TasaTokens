"""Informe principal: perfil, herramientas instaladas y recomendaciones ordenadas por impacto."""
from pathlib import Path

from . import __version__, analyze, audit, detect, i18n
from . import common as c
from .usage import fmt
from .i18n import _, N_


KINDS = {"salidas": N_("salidas"), "respuesta": N_("respuestas"), "codigo": N_("código"),
         "memoria": N_("memoria"), "medicion": N_("medición")}


def _pct(value):
    return "%.1f %%" % value


def recommendations(data, profile, project, findings):
    p, recs = profile, []

    def add(rank, title, impact, why, how):
        recs.append((rank, title, impact, why, how))

    if not p.total:
        return recs
    threshold, best = max(p.clear.items(), key=lambda kv: kv[1]["cost"], default=(0, {"cost": 0}))
    share = p.share(best["cost"])
    if share >= 2:
        add(share, _("Empieza sesión nueva al cambiar de tarea (/clear en Claude Code, /new en Codex)"),
            _("techo ~%s si cortaras al llegar a %s de contexto") % (_pct(share), fmt(threshold)),
            _("%d de %d sesiones pasaron de 150k; cada petición arrastra de media %s.") % (
                p.long_sessions, p.sessions, fmt(int(p.mean_context))),
            _("Antes de limpiar, pide un resumen de 10 líneas con el estado y las decisiones, y pégalo al empezar. "
            "Para ver cuánto llevas: /context, o una barra de estado como Claude HUD o ccstatusline. "
            "El ahorro real será menor: tras limpiar, el agente suele releer algunos ficheros."))

    out_share = p.share(p.cost["out"])
    kept = p.share(min(p.replies_cost, p.cost["read"] + p.cost["write"]))
    if out_share >= 10:
        add((out_share + kept) * 0.3, _("Baja el esfuerzo de razonamiento en tareas sencillas (/effort)"),
            _("generar respuestas pesa %s, y lo que siguen ocupando en el contexto hasta %s más") % (
                _pct(out_share), _pct(kept)),
            _("El razonamiento cuenta como salida, el tipo de token más caro, y lo escrito se arrastra en "
            "las peticiones siguientes."),
            _("Usa un esfuerzo bajo o medio en tareas mecánicas y deja el alto para diseño o fallos difíciles. "
            "Añade las reglas cortas de docs/reglas.md (solo lo pedido, solo líneas cambiadas). "
            "No recomiendo estilos telegráficos tipo Caveman: las pruebas no muestran ahorro claro."))

    explore = p.share(sum(p.by_category.get(k, {}).get("cost", 0) for k in ("lectura", "busqueda")))
    if explore >= 5:
        how = (_("Pide: \"usa un subagente para localizar X y devuélveme solo rutas y líneas relevantes\". "
               "El subagente lee por su cuenta y a tu sesión vuelve un resumen."))
        if explore >= 15:
            how += (_(" En repositorios grandes, Serena o CodeGraph pueden acotar lecturas: pruébalos solo con "
                    "una comparación controlada (tasatokens compare)."))
        add(explore * (0.6 if p.subagent_sessions < max(1, p.sessions // 5) else 0.3),
            _("Usa subagentes para explorar el código"),
            _("leer y buscar ficheros pesa %s (techo; el subagente también consume)") % _pct(explore),
            _("Has usado subagentes en %d ocasiones en %d sesiones.") % (p.subagent_calls, p.sessions), how)

    written = p.share(p.by_category.get("escritura", {}).get("cost", 0))
    if written >= 4:
        add(written * 0.4, _("Pide cambios puntuales en vez de reescribir ficheros enteros"),
            _("el código que escribe el agente pesa %s (techo)") % _pct(written),
            _("Todo lo que el agente escribe o edita se queda en el contexto hasta el final de la sesión."),
            _("Pide ediciones concretas, no ficheros completos, y que no repita en su respuesta el código que "
            "ya ha escrito. Los ficheros grandes generados (datos, informes), mejor con un script."))

    tests = p.share(p.by_category.get("tests", {}).get("cost", 0))
    if tests >= 1.5:
        add(tests * 0.7, _("Acorta las salidas de tests y compilaciones"),
            _("pesan %s (techo)") % _pct(tests),
            _("Esas salidas se quedan en el contexto hasta el final de la sesión."),
            _("Usa la salida resumida del propio programa (-q, --silent, -v q). Si no basta, RTK filtra estas "
            "salidas; las pruebas ajenas le dan un efecto pequeño, así que compáralo antes y después."))

    big = p.share(p.big_outputs.get("cost", 0))
    if big >= 2:
        add(big * 0.7, _("Evita salidas enormes de comandos"),
            _("%d salidas de más de %s caracteres pesan %s") % (p.big_outputs["calls"], fmt(analyze.BIG_OUTPUT), _pct(big)),
            _("Una salida grande se paga en cada petición posterior de la sesión."),
            _("Filtra en el propio comando (| tail -n 50, Select-Object -Last 50, --since 10m). En Claude Code "
            "puedes bajar el tope con BASH_MAX_OUTPUT_LENGTH (30.000 caracteres por defecto) y "
            "MAX_MCP_OUTPUT_TOKENS (25.000 tokens) en el bloque env de settings.json. Context Mode y "
            "Headroom apuntan a esto, pero en pruebas ajenas encarecieron: solo tras compararlos."))

    if p.mean_entry > 35_000:
        excess = (p.mean_entry - 20_000) * p.requests * analyze.W_READ
        add(p.share(excess), _("Reduce lo que se carga al empezar cada sesión"),
            _("empiezas con %s de contexto de media (techo ~%s si bajara a 20k)") % (
                fmt(int(p.mean_entry)), _pct(p.share(excess))),
            _("Instrucciones, servidores MCP, plugins y descripciones de skills se reenvían en cada petición."),
            _("Mira /context en Claude Code para ver qué ocupa y desactiva lo que no uses."))

    project = Path(project).resolve()
    files = audit.claude_instructions(project)
    size = c.estimate_tokens(sum(len(t) for _unused, t in files))
    lines = max((len(t.splitlines()) for _unused, t in files), default=0)
    if size > 2500 or lines > audit.MAX_LINES:
        share = p.share(size * p.requests * analyze.W_READ)
        add(share, _("Recorta CLAUDE.md (y los ficheros que importa con @)"),
            _("~%s tokens en cada petición (~%s, aproximado)") % (fmt(size), _pct(share)),
            _("Se envía completo en cada petición de cada sesión de este proyecto."),
            _("Deja solo lo que aplica a casi todas las tareas (menos de 200 líneas). Lo específico, a skills "
            "propias o reglas con `paths`: se cargan solo cuando hacen falta."))

    has = {t: data.stats[t + "_files"] > 0 for t in ("claude", "codex")}
    flagged = [f.tool for f in findings if f.uses == 0 and not f.tool.hidden and f.tool.kind != "medicion"]
    for tool, servers in (("claude", audit.claude_mcp(project)), ("codex", audit.codex_mcp(project))):
        used = {s for t, s in data.mcp_used if t == tool}
        idle = [n for n in servers if has[tool] and n not in used and not any(t.matches(n) for t in flagged)]
        if idle:
            add(1.0, _("Desactiva servidores MCP que no usas (%s)") % tool,
                _("ocupan contexto en cada petición: sus definiciones, o al menos sus nombres si la búsqueda de "
                  "herramientas está activa"),
                _("Sin uso en el periodo: %s.") % ", ".join(c.clean(n, 30) for n in sorted(idle)[:6]),
                _("Quítalos de la configuración o actívalos solo en los proyectos que los necesitan."))

    for f in findings:
        if f.tool.kind != "medicion" and f.uses == 0 and not f.tool.hidden:
            add(1.5, _("Quita %s si no lo necesitas") % f.tool.name, _("instalado sin uso en el periodo"),
                _("Si es un MCP, plugin o skill, ocupa contexto en cada sesión sin aportar."),
                _("Desactívalo y, tras unos días, compara con `tasatokens compare --before AAAA-MM-DD`."))

    if p.repeated:
        names = ", ".join(_("%s (%d sesiones)") % (c.clean(n, 30), k) for n, k in p.repeated[:5])
        add(1.2, _("Convierte en skill lo que repites en muchas sesiones"),
            _("evita que el agente redescubra los mismos pasos"),
            _("Comandos que usas varias veces en muchas sesiones: %s.") % names,
            _("Crea una skill con los pasos y comandos exactos (y lo que suele fallar). Se carga solo cuando "
            "hace falta y ahorra exploración y reintentos."))

    reread = c.estimate_tokens(sum(data.reread_chars.values()))
    if reread > 50_000:
        add(p.share(reread * p.write_weight), _("Evita releer ficheros que no han cambiado"),
            _("~%s tokens en relecturas") % fmt(reread),
            _("El agente volvió a leer ficheros sin editarlos entre medias."),
            _("Añade a CLAUDE.md: \"no releas un fichero que no ha cambiado\"."))
    recs.sort(key=lambda r: -r[0])
    return recs


def report(data, project, days):
    p = analyze.build(data, days)
    findings = detect.assess(project, data, p)
    out = [_("TASATOKENS: qué te ahorra tokens a ti (últimos %d días). Solo lectura, sin red.") % days, ""]
    if not p.total:
        out.append(_("No hay consumo registrado en el periodo. Prueba con --days 60."))
        return "\n".join(out) + "\n"

    out.append(_("1. TU PERFIL"))
    out.append(_("  %d sesiones (+%d de subagentes), %d peticiones.") % (p.sessions, p.subagent_sessions, p.requests))
    out.append(_("  Contexto medio por petición: %s. Al empezar una sesión: %s. Máximo: %s.") % (
        fmt(int(p.mean_context)), fmt(int(p.mean_entry)), fmt(p.max_context)))
    out.append(_("  Peso estimado (precios de la API como referencia): releer contexto %s, escribir en caché %s, "
               "entrada nueva %s, respuestas %s.") % tuple(_pct(p.share(p.cost[k])) for k in ("read", "write", "new", "out")))
    context = p.cost["read"] + p.cost["write"] + p.cost["new"]
    outputs = sum(slot["cost"] for slot in p.by_category.values())
    replies = min(p.replies_cost, max(0.0, context - p.entry_cost - outputs))
    rest = max(0.0, context - p.entry_cost - outputs - replies)
    out.append(_("  De dónde sale ese contexto:"))
    for label, value in ((_("inicio de sesión (instrucciones, herramientas, skills)"), p.entry_cost),
                         (_("respuestas del agente que siguen en el contexto (como mucho)"), replies),
                         (_("salidas de herramientas y código escrito"), outputs),
                         (_("resto (tus mensajes, adjuntos, avisos del sistema)"), rest)):
        out.append("    %-62s %6s" % (label, _pct(p.share(value))))
    out.append("")
    out.append(_("  Salidas de herramientas, por lo que cuestan mientras siguen en el contexto:"))
    rows = sorted(p.by_category.items(), key=lambda kv: -kv[1]["cost"])
    for key, slot in rows:
        out.append(_("    %-30s %6s  %5d veces  %s tokens") % (
            _(analyze.CATEGORIES[key]), _pct(p.share(slot["cost"])), slot["calls"], fmt(slot["tokens"])))
    out.append("")

    out.append(_("2. HERRAMIENTAS DE AHORRO DETECTADAS"))
    if not findings:
        out.append(_("  Ninguna de las %d del catálogo.") % len(detect.TOOLS))
    for f in findings:
        out.append("  - %s [%s] (%s)" % (f.tool.name, _(KINDS.get(f.tool.kind, f.tool.kind)), ", ".join(f.sources)))
        out.append("    %s" % f.verdict)
        out.append(_("    Qué se sabe: %s") % _(f.tool.evidence))
    out.append("")

    out.append(_("3. RECOMENDACIONES (de más a menos impacto)"))
    recs = recommendations(data, p, project, findings)
    if not recs:
        out.append(_("  Nada destacable: tu uso ya es eficiente."))
    for n, (_unused, title, impact, why, how) in enumerate(recs, 1):
        out.append("  %d. %s" % (n, title))
        out.append(_("     Impacto: %s.") % impact)
        out.append(_("     Por qué: %s") % why)
        out.append(_("     Cómo: %s") % how)
    out.append("")
    out.append(_("Los techos son el máximo teórico calculado con tus registros, no un ahorro garantizado,"))
    out.append(_("y se solapan (una salida enorme de tests cuenta en ambos): no se suman."))
    out.append(_("Para saber si algo funciona de verdad: `tasatokens compare --before AAAA-MM-DD`."))
    out.append(_notes(data))
    return "\n".join(out) + "\n"


def as_dict(data, project, days):
    """Lo mismo que el informe, en datos: para guardarlo, compararlo o juntar varios equipos a mano.

    Contiene lo mismo que el informe de texto (nombres de herramientas, MCP y comandos frecuentes),
    nada más: ni rutas completas ni contenido de las sesiones.
    """
    p = analyze.build(data, days)
    findings = detect.assess(project, data, p) if p.total else []
    out = {"tasatokens": __version__, "days": days, "language": i18n.LANG,
           "files": {"claude": data.stats["claude_files"], "codex": data.stats["codex_files"],
                     "codex_compressed_skipped": data.stats["compressed_skipped"]}}
    if not p.total:
        out["profile"] = None
        return out
    out["profile"] = {
        "sessions": p.sessions, "subagent_sessions": p.subagent_sessions, "requests": p.requests,
        "mean_context": int(p.mean_context), "mean_entry": int(p.mean_entry), "max_context": p.max_context,
        "cost_share_pct": {k: round(p.share(p.cost[k]), 2) for k in ("read", "write", "new", "out")},
        "outputs": {k: {"cost_share_pct": round(p.share(v["cost"]), 2), "calls": v["calls"], "tokens": v["tokens"]}
                    for k, v in sorted(p.by_category.items(), key=lambda kv: -kv[1]["cost"])},
    }
    out["tools"] = [{"id": f.tool.id, "name": f.tool.name, "kind": f.tool.kind, "sources": list(f.sources),
                     "uses": f.uses, "verdict": f.verdict} for f in findings]
    out["recommendations"] = [{"score": round(rank, 2), "title": title, "impact": impact, "why": why, "how": how}
                              for rank, title, impact, why, how in recommendations(data, p, project, findings)]
    return out


def _notes(data):
    s = data.stats
    text = _("Ficheros leídos: Claude %d, Codex %d.") % (s["claude_files"], s["codex_files"])
    if s["compressed_skipped"]:
        text += _(" AVISO: %d sesiones de Codex comprimidas no leídas (hace falta Python 3.14+).") % s["compressed_skipped"]
    return text
