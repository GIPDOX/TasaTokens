"""Comparar antes y después de una fecha, o dos sesiones que hicieron la misma tarea."""
from statistics import median

from . import analyze
from . import common as c
from .usage import fmt
from .i18n import _, N_


def _metrics(sessions):
    requests = [r for s in sessions for r in s.requests]
    if not requests:
        return None
    costs = [sum(sum(analyze.weighted(r).values()) for r in s.requests) for s in sessions]
    return {
        N_("sesiones"): len(sessions),
        N_("peticiones por sesión"): len(requests) / len(sessions),
        N_("contexto medio por petición"): sum(r.context for r in requests) / len(requests),
        N_("contexto al empezar"): sum(s.requests[0].context for s in sessions) / len(sessions),
        N_("salida por petición"): sum(r.out for r in requests) / len(requests),
        N_("coste por petición"): sum(sum(analyze.weighted(r).values()) for r in requests) / len(requests),
        N_("coste por sesión (mediana)"): median(costs),
    }


def _table(left, right, names):
    lines = ["  %-30s %14s %14s %9s" % ("", names[0], names[1], _("cambio"))]
    for key in left:
        a, b = left[key], right[key]
        change = "%+.0f %%" % (100.0 * (b - a) / a) if a and key != "sesiones" else "-"
        show = (lambda v: str(int(v))) if key == "sesiones" else (lambda v: fmt(int(round(v))))
        lines.append("  %-30s %14s %14s %9s" % (_(key), show(a), show(b), change))
    return lines


def by_date(data, date):
    main = [s for s in data.sessions.values() if not s.subagent]
    when = c.parse_time(date + "T00:00:00")
    if when is None:
        return _("Fecha no válida: usa AAAA-MM-DD.\n")
    before = _metrics([s for s in main if s.start < when])
    after = _metrics([s for s in main if s.start >= when])
    if not before or not after:
        return _("Hace falta actividad antes y después del %s.\n") % date
    out = [_("COMPARACIÓN antes y después del %s (sesiones principales)") % date, ""]
    out += _table(before, after, (_("antes"), _("después")))
    out.append("")
    out.append(_("Coste = tokens ponderados con los precios de la API como referencia."))
    out.append(_("Las tareas de cada periodo son distintas: esto es un indicio, no una prueba."))
    if min(before["sesiones"], after["sesiones"]) < 5:
        out.append(_("AVISO: menos de 5 sesiones en un lado; la comparación es poco fiable."))
    out.append(_("Para una prueba fiable: misma tarea, desde el mismo estado, con y sin el cambio, "
               "al menos 3 veces cada una, y compara con `tasatokens compare --sessions A B`."))
    return "\n".join(out) + "\n"


def by_sessions(data, first, second):
    groups = []
    for prefix in (first, second):
        chosen = [s for s in data.sessions.values() if s.key.startswith(prefix) and not s.subagent]
        subs = [s for s in data.sessions.values() if s.subagent and s.key.startswith(prefix)]
        if not chosen:
            return _("No hay ninguna sesión que empiece por '%s' en el periodo.\n") % c.clean(prefix)
        groups.append(_metrics(chosen + subs))
    out = [_("COMPARACIÓN de sesiones (incluye sus subagentes)"), ""]
    out += _table(groups[0], groups[1], (c.clean(first, 14), c.clean(second, 14)))
    out.append("")
    out.append(_("Comprueba también que el resultado de las dos fue igual de bueno: tasatokens no mide calidad."))
    return "\n".join(out) + "\n"
