"""Utilidades comunes. Todo es de solo lectura."""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")


def clean(text, width=60):
    """Quita secuencias de control (nombres leídos de ficheros ajenos) y recorta."""
    text = _CONTROL.sub("?", str(text))
    return text if len(text) <= width else text[: width - 3] + "..."


def home():
    return Path.home()


def claude_dirs():
    env = os.environ.get("CLAUDE_CONFIG_DIR")
    if env:
        return [Path(p.strip()) for p in env.split(",") if p.strip()]
    return [home() / ".claude", home() / ".config" / "claude"]


def codex_dir():
    env = os.environ.get("CODEX_HOME")
    return Path(env) if env else home() / ".codex"


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None


def read_json(path):
    text = read_text(path)
    if text is None:
        return {}
    try:
        data = json.loads(text)
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def parse_time(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        seconds = value / 1000 if value > 1e11 else value  # milisegundos o segundos
        try:
            return datetime.fromtimestamp(seconds, timezone.utc)
        except (OverflowError, OSError, ValueError):
            return None
    if not isinstance(value, str):
        return None
    value = value.replace("Z", "+00:00")
    # Python < 3.11 solo admite 0, 3 o 6 decimales.
    value = re.sub(r"\.(\d+)", lambda m: "." + (m.group(1) + "000000")[:6], value)
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def recent(path, since):
    if since is None:
        return True
    try:
        return path.stat().st_mtime >= since.timestamp()
    except OSError:
        return False


def zstd_available():
    """Python 3.14+ trae zstd en la biblioteca estándar; antes no hay forma de leer .zst sin dependencias."""
    try:
        from compression import zstd  # noqa: F401
    except ImportError:
        return False
    return True


def open_text(path):
    """Abre un registro como texto; los .zst (Codex) se descomprimen al vuelo si Python lo permite."""
    if str(path).endswith(".zst"):
        from compression import zstd
        return zstd.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def jsonl(path, stats):
    """Recorre un .jsonl (o .jsonl.zst) línea a línea; cuenta lo que no se puede leer."""
    try:
        with open_text(path) as handle:
            for line in handle:
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except (ValueError, RecursionError):
                    stats["bad_lines"] += 1
                    continue
                if isinstance(item, dict):
                    yield item
    except OSError:
        stats["bad_files"] += 1


def as_dict(value):
    return value if isinstance(value, dict) else {}


def as_int(value):
    return value if isinstance(value, int) and value >= 0 else 0


def folder_name(cwd):
    """Solo el nombre de la carpeta, sirva la ruta de Windows o de Linux."""
    if not isinstance(cwd, str) or not cwd:
        return "?"
    return re.split(r"[\\/]+", cwd.rstrip("\\/"))[-1] or "?"


_SEGMENTS = re.compile(r"&&|\|\||[;|\n]")
# PowerShell: `$x = <comando>` (lo de la derecha se ejecuta). Bash: `VAR=valor <comando>`.
_ASSIGN = re.compile(r"^\s*(?:\$[\w:{}]+\s*=(?!=)\s*|[A-Za-z_]\w*=(?:\"[^\"]*\"|'[^']*'|\S*)\s+)")
_QUOTED = re.compile(r"""^\s*(["'])(.+?)\1""")
SHELLS = {"powershell", "pwsh", "cmd", "bash", "sh"}


def _program(word):
    name = re.split(r"[\\/]", word.strip("\"'"))[-1]
    return re.sub(r"\.(exe|cmd|bat|ps1|com)$", "", name, flags=re.I)


def programs(command):
    """Lista de (programa, resto de palabras) por tramo del comando.

    Entiende `$x = cmd`, `VAR=1 cmd`, `& "C:\\ruta con espacios\\tool.exe" args`
    y envoltorios como `powershell -Command ...` o `cmd /c ...`.
    """
    if isinstance(command, list):
        command = " ".join(str(p) for p in command)
    if not isinstance(command, str):
        return []
    found = []
    for segment in _SEGMENTS.split(command):
        segment = segment.strip()
        while True:
            match = _ASSIGN.match(segment)
            if not match:
                break
            segment = segment[match.end():]
        segment = re.sub(r"^[&.]\s+", "", segment)
        if segment.startswith("(") or segment.startswith("$"):
            continue  # expresion, no un programa
        quoted = _QUOTED.match(segment)
        if quoted:
            program, rest = _program(quoted.group(2)), segment[quoted.end():].split()
        else:
            words = segment.split()
            if not words:
                continue
            program, rest = _program(words[0]), words[1:]
        while program.lower() in SHELLS and rest:
            rest = [w for w in rest if not w.startswith(("-", "/"))]
            if not rest:
                break
            program, rest = _program(rest[0]), rest[1:]
        if program:
            found.append((program, rest))
    return found


def estimate_tokens(chars):
    """Estimacion gruesa: unos 4 caracteres por token."""
    return (chars + 3) // 4
