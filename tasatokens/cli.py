import argparse
import json
import sys
from datetime import datetime, timedelta

from . import __version__, advise, audit, compare, diagnose, logs, usage
from . import i18n
from .i18n import _


def positive(value):
    number = int(value)
    if not 1 <= number <= 3650:
        raise argparse.ArgumentTypeError(_("usa un número de días entre 1 y 3650"))
    return number


def parser():
    p = argparse.ArgumentParser(
        prog="tasatokens",
        description=_("Te dice qué te ahorra tokens a ti en Claude Code y Codex. Solo lectura, sin red."))
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--lang", choices=("es", "en"), help=_("idioma del informe (por defecto, el del sistema)"))
    sub = p.add_subparsers(dest="command")
    r = sub.add_parser("report", help=_("informe y recomendaciones (por defecto)"))
    r.add_argument("--project", default=".", help=_("carpeta del proyecto para revisar instrucciones y MCP"))
    r.add_argument("--json", action="store_true", help=_("el mismo informe en JSON, para guardarlo o compararlo"))
    k = sub.add_parser("compare", help=_("antes y después de una fecha, o dos sesiones"))
    group = k.add_mutually_exclusive_group(required=True)
    group.add_argument("--before", metavar="AAAA-MM-DD", help=_("fecha del cambio"))
    group.add_argument("--sessions", nargs=2, metavar=("A", "B"), help=_("inicio de los id de dos sesiones"))
    u = sub.add_parser("usage", help=_("tokens gastados"))
    u.add_argument("--by", choices=sorted(usage.KEYS), default="day", help=_("agrupar por"))
    u.add_argument("--session", help=_("solo las sesiones cuyo id empiece así"))
    a = sub.add_parser("audit", help=_("qué gasta tokens sin aportar"))
    a.add_argument("--project", default=".", help=_("carpeta del proyecto (por defecto, la actual)"))
    sub.add_parser("diagnose", help=_("estructura de los registros, sin contenido"))
    for s, days in ((r, 30), (k, 60), (u, 7), (a, 14)):
        s.add_argument("--days", type=positive, default=days, help=_("días hacia atrás (por defecto %d)") % days)
        s.add_argument("--tool", choices=("all", "claude", "codex"), default="all")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    # El idioma se decide antes de crear el parser, para que la ayuda salga traducida.
    lang, rest, skip = None, [], False
    for index, arg in enumerate(argv):
        if skip:
            skip = False
        elif arg == "--lang" and index + 1 < len(argv):
            lang, skip = argv[index + 1], True
        elif arg.startswith("--lang="):
            lang = arg.split("=", 1)[1]
        else:
            rest.append(arg)
    argv = rest
    i18n.set_lang(lang)
    if not argv or argv[0].startswith("-") and argv[0] not in ("-h", "--help", "--version"):
        argv = ["report"] + argv
    args = parser().parse_args(argv)
    if args.command == "diagnose":
        sys.stdout.write(diagnose.report())
        return 0
    # "7 días" = hoy y los 6 anteriores, desde las 00:00 locales.
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    since = (today - timedelta(days=args.days - 1)).astimezone()
    data = logs.load(args.tool, since)
    if args.command == "report":
        if args.json:
            sys.stdout.write(json.dumps(advise.as_dict(data, args.project, args.days), ensure_ascii=False, indent=2) + "\n")
        else:
            sys.stdout.write(advise.report(data, args.project, args.days))
    elif args.command == "compare":
        if args.before:
            sys.stdout.write(compare.by_date(data, args.before))
        else:
            sys.stdout.write(compare.by_sessions(data, *args.sessions))
    elif args.command == "usage":
        if args.session:
            data.requests = [r for r in data.requests if r.session.startswith(args.session)]
        sys.stdout.write(usage.report(data, args.by))
    elif args.command == "audit":
        sys.stdout.write(audit.report(data, args.project, args.days))
    return 0
