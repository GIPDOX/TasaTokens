"""Informe de consumo. Con suscripcion importan los tokens, no el precio."""
from . import common as c
from .i18n import _, N_

KEYS = {
    "day": lambda r: r.time.astimezone().strftime("%Y-%m-%d"),
    "project": lambda r: r.project,
    "session": lambda r: r.time.astimezone().strftime("%m-%d ") + r.session[:36],
    "model": lambda r: r.model,
}


LABELS = {"day": N_("día"), "project": N_("proyecto"), "session": N_("sesión"), "model": N_("modelo")}


def fmt(number):
    for limit, suffix in ((1_000_000, "M"), (1_000, "k")):
        if number >= limit:
            return "%.1f%s" % (number / limit, suffix)
    return str(number)


def summarize(requests, by):
    groups = {}
    for r in requests:
        key = (r.tool, KEYS[by](r))
        g = groups.setdefault(key, {"n": 0, "new": 0, "write": 0, "read": 0, "out": 0, "peak": 0, "first": r.time})
        g["n"] += 1
        for name in ("new", "write", "read", "out"):
            g[name] += getattr(r, name)
        g["peak"] = max(g["peak"], r.new + r.write + r.read)
        g["first"] = min(g["first"], r.time)
    return groups


def report(data, by="day"):
    if not data.requests:
        return _("No hay consumo registrado en el periodo.\n") + notes(data)
    head = "%-7s %-42s %6s %8s %8s %8s %8s %9s" % (
        _("origen"), _(LABELS[by]), _("pet."), _("entrada"), _("caché+"), _("caché"), _("salida"), _("ctx max"))
    lines = [head, "-" * len(head)]
    groups = summarize(data.requests, by)
    for (tool, key), g in sorted(groups.items(), key=lambda kv: (kv[0][0], kv[1]["first"])):
        lines.append("%-7s %-42s %6d %8s %8s %8s %8s %9s" % (
            tool, c.clean(key, 42), g["n"], fmt(g["new"]), fmt(g["write"]),
            fmt(g["read"]), fmt(g["out"]), fmt(g["peak"])))
    lines.append("-" * len(head))
    for tool in sorted({r.tool for r in data.requests}):
        mine = [r for r in data.requests if r.tool == tool]
        total = {k: sum(getattr(r, k) for r in mine) for k in ("new", "write", "read", "out", "write_5m", "write_1h")}
        seen = total["new"] + total["write"] + total["read"]
        share = 100 * total["read"] / seen if seen else 0
        lines.append(_("%s: %d peticiones, %s entrada, %s escritura en caché, %s lectura de caché, %s salida. Servido desde caché: %.0f %%.") % (
            tool, len(mine), fmt(total["new"]), fmt(total["write"]), fmt(total["read"]), fmt(total["out"]), share))
        if tool == "claude" and (total["write_5m"] or total["write_1h"]):
            lines.append(_("claude: duración de la caché escrita: 1 h = %s, 5 min = %s.") % (
                fmt(total["write_1h"]), fmt(total["write_5m"])))
    lines.append("")
    lines.append(_("entrada = sin caché; caché+ = escrita en caché; caché = leída de caché; ctx max = contexto mayor en una petición."))
    return "\n".join(lines) + "\n" + notes(data)


def notes(data):
    s, out = data.stats, []
    out.append(_("Ficheros leídos: Claude %d, Codex %d.") % (s["claude_files"], s["codex_files"]))
    if s["compressed_skipped"]:
        out.append(_("AVISO: %d sesiones de Codex comprimidas (.zst) no se han leído; para leerlas hace falta Python 3.14 o posterior.") % s["compressed_skipped"])
    if s["bad_lines"] or s["bad_files"]:
        out.append(_("AVISO: %d líneas y %d ficheros ilegibles.") % (s["bad_lines"], s["bad_files"]))
    return "\n".join(out) + "\n"
