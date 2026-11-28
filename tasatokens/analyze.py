"""Perfil de uso y techos de ahorro calculados con los registros del usuario.

Pesos: precios de la API como referencia (entrada 1, escritura en caché 1,25 a 5 min
y 2 a 1 h, lectura de caché 0,1, salida 5). Con suscripcion no se publica como pesa
cada tipo en el limite; sirve para comparar, no como factura.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from . import common as c
from .i18n import N_

W_NEW, W_5M, W_1H, W_READ, W_OUT = 1.0, 1.25, 2.0, 0.1, 5.0
HANDOFF = 2000          # tokens de un resumen para continuar tras /clear
BIG_OUTPUT = 20000      # caracteres a partir de los que una salida se considera grande

CATEGORIES = {
    "tests": N_("tests y compilaciones"),
    "lectura": N_("lectura de ficheros"),
    "busqueda": N_("búsquedas y listados"),
    "git": N_("git"),
    "logs": N_("logs y servicios"),
    "web": N_("web"),
    "mcp": N_("herramientas MCP"),
    "agentes": N_("resultados de subagentes"),
    "escritura": N_("código escrito por el agente"),
    "imagenes": N_("imágenes"),
    "otros": N_("otros comandos"),
}

_NOISY = {
    "pytest", "py.test", "tox", "nox", "jest", "vitest", "mocha", "tsc", "eslint", "ruff",
    "mypy", "pylint", "flake8", "make", "cmake", "ninja", "msbuild", "mvn", "mvnw", "gradle",
    "gradlew", "ctest", "playwright", "cypress", "phpunit", "rspec", "terraform", "webpack",
    "vite", "unittest", "npm test", "npm install", "npm ci", "npm run", "pnpm test", "pnpm install",
    "pnpm run", "yarn test", "yarn install", "yarn run", "bun test", "bun install", "bun run",
    "cargo build", "cargo test", "cargo check", "cargo clippy", "go build", "go test", "go vet",
    "dotnet build", "dotnet test", "dotnet restore", "dotnet publish", "docker build",
    "pip install", "uv pip", "uv sync", "poetry install",
}
_READ = {"cat", "type", "get-content", "gc", "head", "tail", "sed", "less", "more", "bat", "nl", "awk", "jq"}
_SEARCH = {"grep", "rg", "find", "ls", "dir", "get-childitem", "gci", "select-string", "findstr",
           "tree", "fd", "wc", "du", "stat"}
_LOGS = {"journalctl", "docker logs", "docker compose", "kubectl logs", "dmesg", "get-eventlog",
         "get-winevent", "systemctl", "pm2", "docker ps", "kubectl get", "kubectl describe"}


def category(out):
    if out.written:
        return "escritura"
    name, program = out.name, out.program.lower()
    first = program.split(" ")[0]
    if name.startswith("mcp__"):
        return "mcp"
    if name in ("Task", "Agent", "spawn_agent"):
        return "agentes"
    if name in ("WebFetch", "WebSearch", "web_search", "web_fetch"):
        return "web"
    if out.image or name == "view_image":
        return "imagenes"
    if name in ("Read", "NotebookRead", "read_file"):
        return "lectura"
    if name in ("Grep", "Glob", "LS", "list_dir", "grep_files"):
        return "busqueda"
    if not program:
        return "otros"
    if program in _NOISY or first in _NOISY:
        return "tests"
    if first == "git":
        return "git"
    if program in _LOGS or first in _LOGS:
        return "logs"
    if first in _READ:
        return "lectura"
    if first in _SEARCH:
        return "busqueda"
    return "otros"


def weighted(r):
    other_write = max(0, r.write - r.write_5m - r.write_1h)
    return {"new": r.new * W_NEW,
            "write": r.write_5m * W_5M + r.write_1h * W_1H + other_write * W_5M,
            "read": r.read * W_READ,
            "out": r.out * W_OUT}


@dataclass
class Profile:
    days: int
    sessions: int = 0
    subagent_sessions: int = 0
    requests: int = 0
    tokens: Counter = field(default_factory=Counter)      # new/write/read/out sin ponderar
    cost: Counter = field(default_factory=Counter)        # ponderado por tipo
    total: float = 0.0
    write_weight: float = W_5M
    mean_context: float = 0.0
    mean_entry: float = 0.0
    long_sessions: int = 0
    max_context: int = 0
    by_category: dict = field(default_factory=dict)       # cat -> {"tokens","cost","calls"}
    big_outputs: dict = field(default_factory=dict)       # {"tokens","cost","calls"}
    clear: dict = field(default_factory=dict)             # umbral -> {"cost","clears"}
    subagent_calls: int = 0
    repeated: list = field(default_factory=list)          # (programa, sesiones)
    per_session: list = field(default_factory=list)       # (inicio, peticiones, contexto, coste, herramienta)
    entry_cost: float = 0.0                               # lo que se carga al empezar, reenviado en cada petición
    replies_cost: float = 0.0                             # respuestas del agente que siguen en el contexto

    def share(self, value):
        return 100.0 * value / self.total if self.total else 0.0


_TRIVIAL = {"?", "cd", "ls", "cat", "echo", "grep", "mkdir", "sleep", "rm", "cp", "mv", "pwd", "true",
            "printf", "head", "tail", "find", "wc", "sed", "awk", "chmod", "touch", "which", "date",
            "python", "python3", "py", "node", "bash", "sh", "powershell", "pwsh", "type", "dir",
            "get-content", "get-childitem", "write-host", "test", "set", "export", "source", "git status",
            "git diff", "git log", "git add", "git show", "rg", "jq", "curl", "start-sleep"}


def simulate_clear(session, threshold, write_weight):
    """Contexto ponderado que se evitaría con /clear (y un resumen) al llegar al umbral."""
    if not session.requests:
        return 0.0, 0
    entry = session.requests[0].context
    offset, saved, clears = 0, 0, 0
    for r in session.requests:
        effective = r.context - offset
        if effective > threshold and threshold > entry + HANDOFF:
            offset += effective - (entry + HANDOFF)
            effective = entry + HANDOFF
            clears += 1
        saved += r.context - effective
    # Lo evitado se habría leido de caché; cada /clear obliga a escribir de nuevo el inicio.
    return max(0.0, saved * W_READ - clears * (entry + HANDOFF) * write_weight), clears


def build(data, days, thresholds=(100_000, 150_000)):
    p = Profile(days)
    if not data.requests:
        return p
    for r in data.requests:
        p.tokens.update({"new": r.new, "write": r.write, "read": r.read, "out": r.out})
        p.cost.update(weighted(r))
    p.total = sum(p.cost.values())
    w5 = sum(r.write_5m for r in data.requests)
    w1 = sum(r.write_1h for r in data.requests)
    if w5 + w1:
        p.write_weight = (w5 * W_5M + w1 * W_1H) / (w5 + w1)
    p.requests = len(data.requests)
    p.mean_context = sum(r.context for r in data.requests) / p.requests
    p.max_context = max(r.context for r in data.requests)

    main = [s for s in data.sessions.values() if not s.subagent]
    p.sessions = len(main)
    p.subagent_sessions = len(data.sessions) - len(main)
    if main:
        p.mean_entry = sum(s.requests[0].context for s in main) / len(main)
    for s in data.sessions.values():
        cuts = sorted(s.compact_at) + [len(s.requests)]
        for i, r in enumerate(s.requests):
            end = next(cut for cut in cuts if cut > i)
            p.replies_cost += r.out * p.write_weight + r.out * (end - i - 1) * W_READ
        base = s.requests[0].context
        p.entry_cost += base * p.write_weight + base * (len(s.requests) - 1) * W_READ
    p.long_sessions = sum(1 for s in main if max(r.context for r in s.requests) > 150_000)

    cats = defaultdict(lambda: {"tokens": 0, "cost": 0.0, "calls": 0})
    big = {"tokens": 0, "cost": 0.0, "calls": 0}
    usage = defaultdict(Counter)   # programa -> sesión -> veces
    for s in data.sessions.values():
        for out in s.outputs:
            tokens = c.estimate_tokens(out.chars)
            cost = tokens * p.write_weight + tokens * out.carried * W_READ
            slot = cats[category(out)]
            slot["tokens"] += tokens
            slot["cost"] += cost
            slot["calls"] += 1
            if out.chars >= BIG_OUTPUT and category(out) not in ("lectura", "agentes"):
                big["tokens"] += tokens
                big["cost"] += cost
                big["calls"] += 1
            if out.name in ("Task", "Agent", "spawn_agent"):
                p.subagent_calls += 1
            if out.program and not s.subagent:
                usage[out.program][s.key] += 1
    p.by_category = dict(cats)
    p.big_outputs = big

    for threshold in thresholds:
        total, clears = 0.0, 0
        for s in main:
            saved, n = simulate_clear(s, threshold, p.write_weight)
            total += saved
            clears += n
        p.clear[threshold] = {"cost": total, "clears": clears}

    minimum = max(3, len(main) // 5)
    for program, sessions in usage.items():
        frequent = sum(1 for n in sessions.values() if n >= 2)
        if program.lower() not in _TRIVIAL and frequent >= minimum:
            p.repeated.append((program, frequent))
    p.repeated.sort(key=lambda x: -x[1])

    for s in main:
        cost = sum(sum(weighted(r).values()) for r in s.requests)
        ctx = sum(r.context for r in s.requests) / len(s.requests)
        p.per_session.append((s.start, len(s.requests), ctx, cost, s.tool))
    return p
