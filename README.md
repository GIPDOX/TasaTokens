# TasaTokens

**¿Te sirven de verdad las herramientas para ahorrar tokens en Claude Code y Codex? ¿Y cuál te serviría?**

TasaTokens lee tus sesiones en tu propio equipo y responde con tus números:

- **Dónde se te van los tokens:** el contexto que arrastras, las respuestas del agente, las salidas de comandos, la lectura de ficheros…
- **Qué herramientas de ahorro tienes instaladas** (RTK, Context Mode, Caveman, Serena, CodeGraph, Claude Mem, Token Savior… 21 en total) y si las estás usando.
- **Qué te recomendaría, ordenado por impacto:** herramientas, pero también hábitos y configuración (`/clear`, `/effort`, subagentes, un `CLAUDE.md` más corto, skills propias, MCP que sobran).

Cada recomendación lleva su **techo de ahorro**: lo máximo que podría ahorrarte, calculado con tus registros. Si las salidas de tests suponen el 3 % de tu consumo, ningún compresor de salidas te ahorrará más de un 3 %.

*English summary [below](#english).*

## Así funciona

![Demo de TasaTokens: informe y comparación](https://raw.githubusercontent.com/GIPDOX/TasaTokens/main/docs/demo/demo-es.gif)

*Datos simulados de ejemplo.*

En el ejemplo, lo que más pesa es la longitud de las sesiones. Tras empezar a cortarlas al cambiar de tarea, `compare` muestra el cambio.

## Privacidad

- **Solo lectura:** no escribe ningún fichero ni cambia tu configuración.
- **Sin red:** ni telemetría, ni actualizaciones, ni llamadas a modelos.
- Sin dependencias: solo la biblioteca estándar de Python. No lanza otros programas.
- No muestra prompts, respuestas, código ni argumentos de comandos. Sí muestra nombres de proyectos, ficheros, herramientas y programas: revísalo antes de compartir un informe.
- Las pruebas comprueban el código fuente: solo importa módulos permitidos y no contiene llamadas de escritura.

## Requisitos

Python 3.9 o superior, en Windows, Linux o macOS. Sin dependencias. Para leer las sesiones comprimidas de Codex (`.jsonl.zst`) hace falta Python 3.14 o superior.

## Instalación

Con [pipx](https://pipx.pypa.io) (recomendado: lo instala aislado y crea el comando `tasatokens`):

```bash
pipx install tasatokens
```

O con pip: `pip install tasatokens`. Para actualizar: `pipx upgrade tasatokens`. La versión en desarrollo, desde GitHub: `pipx install git+https://github.com/GIPDOX/TasaTokens` (necesita git).

**Sin instalar nada:** descarga el repo y, dentro de la carpeta, usa `python -m tasatokens` en lugar de `tasatokens`. En Windows sirve `py -m tasatokens`. Así funciona también en un servidor por SSH.

## Uso

```bash
tasatokens                                   # informe de los últimos 30 días
tasatokens --days 60 --project ~/mi-proyecto
tasatokens compare --before 2026-11-20       # ¿mejoró algo desde que cambié X?
tasatokens compare --sessions abc123 def456  # misma tarea con y sin un cambio
tasatokens usage --by session                # consumo por sesión, día, proyecto o modelo
tasatokens --lang en                         # informe en inglés
tasatokens --json > informe.json             # el mismo informe en datos, para guardarlo o compararlo
```

El informe sale en español si tu sistema está en español y en inglés en cualquier otro caso; `--lang es` o `--lang en` lo fuerzan.

`--project` sirve para revisar las instrucciones (`CLAUDE.md`, `AGENTS.md`), los servidores MCP y las skills de ese proyecto. El análisis de consumo usa todas tus sesiones.

Para guardar el informe en un fichero: `tasatokens > informe.txt`.

## Cómo calcula

- **Coste ponderado:** cada tipo de token pesa como en los precios de la API (entrada 1, escritura en caché 1,25 a 5 min y 2 a 1 h, lectura de caché 0,1, salida 5). Con suscripción no se publica cómo pesa cada tipo en tu límite: úsalo para comparar, no como factura.
- **Lo que arrastra el contexto:** cada salida de herramienta, cada fichero que escribe el agente y cada respuesta suya cuestan al entrar y otra vez en cada petición posterior, hasta el final de la sesión o hasta una compactación. TasaTokens cuenta cuántas peticiones arrastra cada cosa.
- **`/clear`:** simula cortar la sesión al llegar a 100.000 y 150.000 tokens, añadiendo un resumen de 2.000 para continuar, y descuenta volver a escribir el inicio.
- **Herramientas instaladas:** busca sus nombres en hooks, MCP, plugins, skills, barra de estado, proxy y en los propios registros. Si aparece, compara tus cifras antes y después de la primera vez que se usó.

## Límites

- Los techos son máximos teóricos y se solapan: no se suman ni están garantizados.
- Antes y después no demuestra causa, porque cambian las tareas. Para una prueba de verdad, repite la misma tarea con y sin el cambio y usa `compare --sessions`.
- No mide la calidad del resultado.
- La parte de respuestas del agente es un máximo: no siempre se conserva el razonamiento de turnos anteriores.
- Las herramientas que actúan por hook o proxy (RTK, Headroom) no dejan rastro de uso en los registros.
- Los formatos de registro no son una interfaz estable y el catálogo envejece: revisa las fechas.
- Las sesiones de Codex comprimidas (`.zst`) solo se leen con Python 3.14 o superior; con versiones anteriores se avisa de cuántas faltan.

## Proyectos parecidos

Hay muchas herramientas para medir el consumo (ccusage, Codeburn, tokstat, Token Meter, TokenTracker…) y algunas que también aconsejan, como [tokenomics](https://github.com/galando/tokenomics), que busca patrones de uso que desperdician tokens. TasaTokens se centra en otra pregunta: **si las herramientas de ahorro que tienes, o que piensas instalar, te compensan a ti**, con un techo calculado para cada opción y sin instalar ni modificar nada.

## Otros comandos

- `audit`: revisión detallada de instrucciones, MCP, skills, salidas grandes, relecturas y ajustes de privacidad.
- `diagnose`: estructura de tus registros de Claude Code y Codex (tipos de evento, claves, versión), sin contenido. Útil para informar de un fallo de lectura.

## Pruebas

```bash
python3 -m unittest discover -s tests
```

Usan datos simulados; nunca leen tus registros.

---

## English

**Do token-saving tools for Claude Code and Codex actually help you? Which one would?**

TasaTokens reads your local Claude Code and Codex session logs and tells you, with your own numbers:

- where your tokens go (carried context, agent replies, tool outputs, file reads…);
- which of 21 known token-saving tools you have installed (RTK, Context Mode, Caveman, Serena, CodeGraph, Claude Mem, Token Savior…) and whether you actually use them;
- what to change, ranked by impact, including habits and settings (`/clear`, `/effort`, subagents, a shorter `CLAUDE.md`, your own skills, unused MCP servers).

Each recommendation comes with a **savings ceiling** computed from your logs: the most it could save you.

Read-only, no network, no dependencies (Python 3.9+ standard library; compressed Codex sessions need 3.14+). It never shows prompts, replies, code or command arguments.

![TasaTokens demo: report and comparison](https://raw.githubusercontent.com/GIPDOX/TasaTokens/main/docs/demo/demo-en.gif)

*Simulated example data.*

```bash
pipx install tasatokens
tasatokens --lang en                          # report for the last 30 days
tasatokens --lang en --days 60 --project ~/my-project
tasatokens --lang en compare --before 2026-11-20
tasatokens --lang en --json > report.json     # the same report as data
```

Without installing: inside the repo folder, use `python -m tasatokens` (`py -m tasatokens` on Windows). The report is in English unless your system is set to Spanish; `--lang en` forces it. Optional short rules for your `CLAUDE.md`: [docs/rules.md](https://github.com/GIPDOX/TasaTokens/blob/main/docs/rules.md).

## Licencia / License

MIT. Ver [THIRD_PARTY_NOTICES.md](https://github.com/GIPDOX/TasaTokens/blob/main/THIRD_PARTY_NOTICES.md). En [docs/analisis.md](https://github.com/GIPDOX/TasaTokens/blob/main/docs/analisis.md) está el análisis de las herramientas del catálogo, en [docs/reglas.md](https://github.com/GIPDOX/TasaTokens/blob/main/docs/reglas.md) unas reglas breves opcionales ([inglés](https://github.com/GIPDOX/TasaTokens/blob/main/docs/rules.md)) y en [docs/privacidad.md](https://github.com/GIPDOX/TasaTokens/blob/main/docs/privacidad.md) cómo reducir lo que Claude Code y Codex envían.
