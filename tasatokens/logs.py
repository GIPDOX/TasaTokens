"""Lee los registros locales de Claude Code y Codex y los convierte a un formato comun.

Solo se conservan en memoria cifras, nombres de herramientas, nombres de fichero y
nombres de programa. El texto de prompts, respuestas y código no se guarda.
"""
import json
import re
from collections import Counter
from dataclasses import dataclass, field

from . import common as c


@dataclass
class Request:
    tool: str          # "claude" | "codex"
    session: str
    project: str
    model: str
    time: object
    new: int = 0       # entrada sin caché
    write: int = 0     # escritura en caché
    read: int = 0      # lectura de caché
    out: int = 0       # salida (incluye razonamiento)
    write_5m: int = 0
    write_1h: int = 0

    @property
    def context(self):
        return self.new + self.write + self.read


@dataclass
class Output:
    """Resultado de una herramienta dentro de una sesión."""
    name: str          # herramienta: Bash, Read, mcp__x__y, shell...
    program: str       # programa para comandos ("npm test"), si no ""
    chars: int
    carried: int = 0   # peticiones posteriores que lo arrastran en el contexto
    written: bool = False  # texto escrito por el agente (edición), no devuelto por la herramienta
    image: bool = False    # el resultado incluye imágenes


@dataclass
class Session:
    tool: str
    key: str
    project: str = "?"
    subagent: bool = False
    requests: list = field(default_factory=list)
    outputs: list = field(default_factory=list)
    compactions: int = 0
    compact_at: list = field(default_factory=list)   # peticiones tras las que se compacto

    @property
    def start(self):
        return min((r.time for r in self.requests), default=None)


@dataclass
class Data:
    requests: list = field(default_factory=list)
    sessions: dict = field(default_factory=dict)              # (tool, clave) -> Session
    output_chars: Counter = field(default_factory=Counter)  # etiqueta -> caracteres
    output_calls: Counter = field(default_factory=Counter)
    rereads: Counter = field(default_factory=Counter)       # fichero -> relecturas
    reread_chars: Counter = field(default_factory=Counter)
    mcp_used: set = field(default_factory=set)              # (tool, servidor)
    skills_used: set = field(default_factory=set)           # (tool, skill)
    signals: Counter = field(default_factory=Counter)       # (tool, "mcp:x" | "cmd:x" | "skill:x") -> usos
    first_seen: dict = field(default_factory=dict)          # misma clave -> primera fecha
    stats: Counter = field(default_factory=Counter)

    def signal(self, tool, key, when):
        self.signals[(tool, key)] += 1
        if when and ((tool, key) not in self.first_seen or when < self.first_seen[(tool, key)]):
            self.first_seen[(tool, key)] = when

    def session(self, tool, key, project="?", subagent=False):
        found = self.sessions.get((tool, key))
        if found is None:
            found = self.sessions[(tool, key)] = Session(tool, key, project, subagent)
        if found.project == "?" and project != "?":
            found.project = project
        return found


_PROGRAM = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,30}$")
_WITH_SUBCOMMAND = {"git", "npm", "pnpm", "yarn", "dotnet", "cargo", "go", "docker", "pip", "kubectl", "uv", "bun"}
_NAVIGATION = {"cd", "pushd", "popd", "set-location", "sl", "export", "set", "source", "true"}
_SKILL_PATH = re.compile(r"[\\/]skills[\\/](?:\.system[\\/])?([^\\/\"']+)[\\/]SKILL\.md")
_JS_COMMAND = re.compile(r"""\bcmd\s*:\s*(["'`])(.*?)\1""", re.S)
_COMMAND_TAG = re.compile(r"<command-name>/?([^<\s]+)</command-name>")
SHELL_TOOLS = ("Bash", "PowerShell", "shell", "exec_command", "local_shell", "exec")


def command_label(command):
    """'git diff --stat' -> 'git diff'. Nunca devuelve argumentos, rutas ni valores."""
    # El primer tramo que sea un programa (se saltan valores como `$env:CI = "1"`).
    found = [(p, r) for p, r in c.programs(command) if _PROGRAM.match(p)]
    # `cd carpeta && npm test` -> npm test: los cambios de carpeta no dicen nada.
    useful = [(p, r) for p, r in found if p.lower() not in _NAVIGATION]
    found = useful or found
    if not found:
        return "?"
    program, rest = found[0]
    if program.lower() in _WITH_SUBCOMMAND and rest and re.match(r"^[a-z][a-z-]{0,20}$", rest[0]):
        return program + " " + rest[0]
    return program


IMAGE_CHARS = 6000   # una imagen ocupa unos 1.500 tokens; se cuenta como 6.000 caracteres
WRITE_TOOLS = ("Write", "Edit", "MultiEdit", "NotebookEdit", "apply_patch")


def _size(content):
    """Caracteres de texto de un resultado de herramienta; cada imagen cuenta como IMAGE_CHARS."""
    if isinstance(content, str):
        return len(content)
    if isinstance(content, list):
        return sum(IMAGE_CHARS if item.get("type") == "image" else _size(item.get("text"))
                   for item in content if isinstance(item, dict))
    if isinstance(content, dict):
        return _size(content.get("content") or content.get("output") or content.get("text"))
    return 0


def _written(name, args):
    """Caracteres que el agente escribe en una edición (quedan en el contexto)."""
    if name == "Write":
        return len(str(args.get("content") or args.get("file_text") or ""))
    if name in ("Edit", "NotebookEdit"):
        return len(str(args.get("old_string") or "")) + len(str(args.get("new_string") or args.get("new_source") or ""))
    if name == "MultiEdit":
        return sum(len(str(e.get("old_string") or "")) + len(str(e.get("new_string") or ""))
                   for e in args.get("edits") or [] if isinstance(e, dict))
    return 0


def _has_image(content):
    return isinstance(content, list) and any(isinstance(i, dict) and i.get("type") == "image" for i in content)


def _mcp_server(name):
    parts = name.split("__")
    return parts[1] if len(parts) >= 3 and parts[0] == "mcp" else None


class _Timeline:
    """Orden de peticiones y salidas de una sesión dentro de un fichero."""

    def __init__(self, session):
        self.session = session
        self.count = 0          # peticiones vistas en este fichero
        self.pending = []       # (Output, petición de inicio, tramo)
        self.ends = []          # petición en la que termina cada tramo (compactación)

    def request(self, request):
        self.session.requests.append(request)
        self.count += 1

    def output(self, out):
        self.pending.append((out, self.count, len(self.ends)))
        self.session.outputs.append(out)

    def compact(self):
        self.ends.append(self.count)
        self.session.compactions += 1
        self.session.compact_at.append(len(self.session.requests))

    def close(self):
        for out, start, segment in self.pending:
            end = self.ends[segment] if segment < len(self.ends) else self.count
            out.carried = max(0, end - start)
        self.pending = []


def load_claude(data, since=None):
    seen = {}
    seen_calls, seen_results = set(), set()
    files = []
    for base in c.claude_dirs():
        root = base / "projects"
        if root.is_dir():
            files.extend(p for p in root.rglob("*.jsonl") if c.recent(p, since))
    for path in sorted(set(files)):
        data.stats["claude_files"] += 1
        sub = "subagents" in path.parts or path.stem.startswith("agent-")
        timelines = {}
        calls = {}   # id -> (nombre, programa, clave de lectura, línea temporal)
        reads = {}   # clave de lectura -> veces desde la última edición
        last_when = None
        for item in c.jsonl(path, data.stats):
            when = c.parse_time(item.get("timestamp")) or last_when
            last_when = when
            if when is None and since is not None:
                continue  # sin fecha no se puede saber si entra en el periodo
            if since and when and when < since:
                continue
            session = str(item.get("sessionId") or path.stem)
            key = session + ("/" + path.stem if sub else "")
            timeline = timelines.get(key)
            if timeline is None:
                state = data.session("claude", key, c.folder_name(item.get("cwd")), sub)
                timeline = timelines[key] = _Timeline(state)
            elif item.get("cwd") and timeline.session.project == "?":
                timeline.session.project = c.folder_name(item.get("cwd"))
            if item.get("isCompactSummary") or item.get("subtype") == "compact_boundary":
                timeline.compact()
                reads.clear()  # tras compactar, releer es legitimo
            message = c.as_dict(item.get("message"))
            content = message.get("content")
            usage = message.get("usage")
            if item.get("type") == "assistant" and isinstance(usage, dict) and when:
                model = str(message.get("model") or "?")
                if model != "<synthetic>":
                    split = c.as_dict(usage.get("cache_creation"))
                    request = Request(
                        "claude", key, c.folder_name(item.get("cwd")), model, when,
                        new=c.as_int(usage.get("input_tokens")),
                        write=c.as_int(usage.get("cache_creation_input_tokens")),
                        read=c.as_int(usage.get("cache_read_input_tokens")),
                        out=c.as_int(usage.get("output_tokens")),
                        write_5m=c.as_int(split.get("ephemeral_5m_input_tokens")),
                        write_1h=c.as_int(split.get("ephemeral_1h_input_tokens")),
                    )
                    # Una respuesta se escribe en varias líneas y puede copiarse a otros ficheros.
                    rid, mid = item.get("requestId"), message.get("id")
                    if mid:
                        ident = (str(mid), str(rid) if rid else session)
                    else:
                        ident = (str(path), data.stats["claude_files"], len(seen))
                    old = seen.get(ident)
                    if old is None:
                        seen[ident] = request
                        timeline.request(request)
                    else:
                        for name in ("new", "write", "read", "out", "write_5m", "write_1h"):
                            setattr(old, name, max(getattr(old, name), getattr(request, name)))
            if isinstance(content, str) and item.get("type") == "user":
                for name in _COMMAND_TAG.findall(content):
                    skill = name.split(":")[-1]
                    data.skills_used.add(("claude", skill))
                    data.signal("claude", "skill:" + skill, when)
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use":
                    ident, name = str(block.get("id")), str(block.get("name") or "?")
                    args = c.as_dict(block.get("input"))
                    server = _mcp_server(name)
                    if server:
                        data.mcp_used.add(("claude", server))
                        data.signal("claude", "mcp:" + server, when)
                    data.signal("claude", "tool:" + name, when)
                    if name == "Skill":
                        skill = str(args.get("skill") or args.get("command") or "").split(":")[-1]
                        data.skills_used.add(("claude", skill))
                        data.signal("claude", "skill:" + skill, when)
                    program, read_key = "", None
                    if name in SHELL_TOOLS:
                        program = command_label(args.get("command"))
                        data.signal("claude", "cmd:" + program, when)
                    target = args.get("file_path") or args.get("notebook_path")
                    if isinstance(target, str):
                        if name == "Read":
                            read_key = (target, str(args.get("offset")), str(args.get("limit")))
                        elif name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                            for k in [k for k in reads if k[0] == target]:
                                del reads[k]
                    if ident not in seen_calls:
                        seen_calls.add(ident)
                        calls[ident] = (name, program, read_key, timeline)
                        if name in WRITE_TOOLS:
                            timeline.output(Output(name, "", _written(name, args), written=True))
                elif block.get("type") == "tool_result":
                    ident = str(block.get("tool_use_id"))
                    if ident in calls and ident not in seen_results:
                        seen_results.add(ident)
                        name, program, read_key, owner = calls[ident]
                        size = _size(block.get("content"))
                        label = name + (": " + program if program else "")
                        data.output_chars["claude  " + label] += size
                        data.output_calls["claude  " + label] += 1
                        owner.output(Output(name, program, size, image=_has_image(block.get("content"))))
                        if read_key and not block.get("is_error"):
                            reads[read_key] = reads.get(read_key, 0) + 1
                            if reads[read_key] > 1:
                                short = c.folder_name(read_key[0])
                                data.rereads[short] += 1
                                data.reread_chars[short] += size
        for timeline in timelines.values():
            timeline.close()
    data.requests.extend(seen.values())


def _codex_usage(value):
    value = c.as_dict(value)
    keys = ("input_tokens", "cached_input_tokens", "cache_creation_tokens",
            "output_tokens", "reasoning_output_tokens", "total_tokens")
    return tuple(c.as_int(value.get(k)) for k in keys) if value else None


def _codex_fork(meta):
    source = c.as_dict(meta.get("source"))
    spawn = c.as_dict(c.as_dict(source.get("subagent")).get("thread_spawn"))
    return bool(meta.get("forked_from_id") or meta.get("parent_thread_id") or spawn.get("parent_thread_id"))


def _first_line_is_fork(path):
    try:
        with c.open_text(path) as handle:
            item = json.loads(handle.readline())
        return _codex_fork(c.as_dict(item.get("payload")))
    except (OSError, EOFError, ValueError, AttributeError, RecursionError):
        return False


def load_codex(data, since=None):
    base = c.codex_dir()
    files, can_unzip = {}, c.zstd_available()
    for folder in ("sessions", "archived_sessions"):
        root = base / folder
        if root.is_dir():
            for path in root.rglob("rollout-*.jsonl*"):
                if not c.recent(path, since):
                    continue
                if path.name.endswith(".jsonl.zst"):
                    key = path.name[:-4]
                    if key in files or path.with_suffix("").exists():
                        continue  # ya está la versión sin comprimir
                    if can_unzip:
                        files[key] = path
                    else:
                        data.stats["compressed_skipped"] += 1
                elif path.suffix == ".jsonl":
                    files[path.name] = path  # la versión sin comprimir manda
    # Primero las sesiones originales: las derivadas copian su historial.
    ordered = sorted(files.values(), key=lambda p: (_first_line_is_fork(p), p.name))
    snapshots, call_ids = set(), set()
    for path in ordered:
        data.stats["codex_files"] += 1
        session, project, model, fork = path.name.split(".jsonl")[0], "?", "?", False
        previous, calls, seen_meta, timeline = None, {}, False, None
        for item in c.jsonl(path, data.stats):
            kind, payload = item.get("type"), c.as_dict(item.get("payload"))
            when = c.parse_time(item.get("timestamp"))
            sub = payload.get("type")
            if kind == "session_meta" and not seen_meta:
                seen_meta = True
                session = str(payload.get("id") or payload.get("session_id") or session)
                project, fork = c.folder_name(payload.get("cwd")), _codex_fork(payload)
            if timeline is None and kind != "session_meta":
                timeline = _Timeline(data.session("codex", session, project, fork))
            if kind == "turn_context":
                model = str(payload.get("model") or model)
            elif kind == "compacted" or (kind == "event_msg" and sub == "context_compacted"):
                if timeline:
                    timeline.compact()
            elif kind == "event_msg" and sub == "token_count":
                info = c.as_dict(payload.get("info"))
                total = _codex_usage(info.get("total_token_usage"))
                last = _codex_usage(info.get("last_token_usage"))
                if total is not None and total == previous:
                    continue  # evento repetido sin consumo nuevo
                if last is None and total is not None:
                    last = tuple(max(0, a - b) for a, b in zip(total, previous or (0,) * 6))
                previous = total if total is not None else previous
                if last is None or not any(last):
                    continue
                if total is not None:
                    if fork and (total, last) in snapshots:
                        continue  # historial heredado de la sesión padre
                    snapshots.add((total, last))
                if not when or (since and when < since):
                    continue
                inp, cached, write, out = last[0], min(last[1], last[0]), last[2], last[3]
                write = min(write, inp - cached)
                request = Request("codex", session, project, model, when,
                                  new=inp - cached - write, write=write, read=cached, out=out)
                data.requests.append(request)
                timeline.request(request)
            elif kind == "event_msg" and sub == "mcp_tool_call_end":
                server = c.as_dict(payload.get("invocation")).get("server")
                if isinstance(server, str) and not (since and when and when < since):
                    data.mcp_used.add(("codex", server))
                    data.signal("codex", "mcp:" + server, when)
            elif kind == "response_item" and sub in ("function_call", "custom_tool_call"):
                if since and when and when < since:
                    continue
                name = str(payload.get("name") or "?")
                raw = payload.get("arguments") if sub == "function_call" else payload.get("input")
                raw_text = raw if isinstance(raw, str) else ""
                args = raw if isinstance(raw, dict) else {}
                if raw_text.startswith("{"):
                    try:
                        args = c.as_dict(json.loads(raw_text))
                    except (ValueError, RecursionError):
                        args = {}
                server = _mcp_server(name)
                if server:
                    data.mcp_used.add(("codex", server))
                    data.signal("codex", "mcp:" + server, when)
                data.signal("codex", "tool:" + name, when)
                command = args.get("command") or args.get("cmd")
                if not command:
                    inner = _JS_COMMAND.search(raw_text) if name == "exec" else None
                    command = inner.group(2) if inner else None
                words = " ".join(map(str, command)) if isinstance(command, list) else str(command or "")
                for skill in _SKILL_PATH.findall(raw_text + " " + words):
                    data.skills_used.add(("codex", skill))
                    data.signal("codex", "skill:" + skill, when)
                if name == "apply_patch" and timeline:
                    timeline.output(Output(name, "", len(raw_text), written=True))
                program = command_label(command) if command else ""
                if program:
                    data.signal("codex", "cmd:" + program, when)
                calls[str(payload.get("call_id"))] = (name, program)
            elif kind == "response_item" and sub in ("function_call_output", "custom_tool_call_output"):
                ident = str(payload.get("call_id"))
                if ident in calls and ident not in call_ids and timeline:
                    call_ids.add(ident)
                    name, program = calls[ident]
                    size = _size(payload.get("output"))
                    label = "codex   " + name + (": " + program if program else "")
                    data.output_chars[label] += size
                    data.output_calls[label] += 1
                    timeline.output(Output(name, program, size))
        if timeline:
            timeline.close()


def load(tool="all", since=None):
    data = Data()
    if tool in ("all", "claude"):
        load_claude(data, since)
    if tool in ("all", "codex"):
        load_codex(data, since)
    for session in data.sessions.values():
        session.requests.sort(key=lambda r: r.time)
    data.sessions = {k: s for k, s in data.sessions.items() if s.requests}
    return data
