# TasaTokens

**¿Te sirven de verdad las herramientas para ahorrar tokens en Claude Code y Codex? ¿Y cuál te serviría?**

TasaTokens lee tus sesiones en tu propio equipo y responde con tus números:

- **Dónde se te van los tokens:** el contexto que arrastras, las respuestas del agente, las salidas de comandos, la lectura de ficheros…
- **Qué herramientas de ahorro tienes instaladas** (RTK, Context Mode, Caveman, Serena, CodeGraph, Claude Mem… 20 en total) y si las estás usando.
- **Qué te recomendaría, ordenado por impacto:** herramientas, pero también hábitos y configuración (`/clear`, `/effort`, subagentes, un `CLAUDE.md` más corto, skills propias, MCP que sobran).

Cada recomendación lleva su **techo de ahorro**: lo máximo que podría ahorrarte, calculado con tus registros. Si las salidas de tests suponen el 3 % de tu consumo, ningún compresor de salidas te ahorrará más de un 3 %.

*English summary [below](#english).*

## Ejemplo

Fragmento de un informe generado con los **datos inventados** de las pruebas (`tests/fixtures.py`): ocho sesiones largas con tests y logs, RTK como hook, Serena instalado sin usar y una barra de estado.

```
1. TU PERFIL
  8 sesiones (+0 de subagentes), 240 peticiones.
  Contexto medio por petición: 258.5k. Al empezar una sesión: 26.5k. Máximo: 490.5k.
  De dónde sale ese contexto:
    inicio de sesión (instrucciones, herramientas, skills)         13.0 %
    respuestas del agente que siguen en el contexto (como mucho)    9.4 %
    salidas de herramientas y código escrito                       46.4 %
    resto (tus mensajes, adjuntos, avisos del sistema)             17.6 %

2. HERRAMIENTAS DE AHORRO DETECTADAS
  - Serena [código] (Claude (MCP))
    Instalada pero sin uso en el periodo. Si es un MCP, plugin o skill, ocupa contexto
    en cada sesión sin aportar: prueba a desactivarla y compara.

3. RECOMENDACIONES (de más a menos impacto)
  1. Empieza sesión nueva al cambiar de tarea (/clear en Claude Code, /new en Codex)
     Impacto: techo ~36.4 % si cortaras al llegar a 150.0k de contexto.
  2. Evita salidas enormes de comandos
     Impacto: 96 salidas de más de 20.0k caracteres pesan 36.7 %.
  3. Acorta las salidas de tests y compilaciones
  ...
```

## Privacidad

- **Solo lectura:** no escribe ningún fichero ni cambia tu configuración.
- **Sin red:** ni telemetría, ni actualizaciones, ni llamadas a modelos.
- Sin dependencias: solo la biblioteca estándar de Python. No lanza otros programas.
- No muestra prompts, respuestas, código ni argumentos de comandos. Sí muestra nombres de proyectos, ficheros, herramientas y programas: revísalo antes de compartir un informe.
- Las pruebas comprueban el código fuente: solo importa módulos permitidos y no contiene llamadas de escritura.

## Requisitos

Python 3.9 o superior, en Windows, Linux o macOS.

## Uso

```bash
git clone https://github.com/GIPDOX/TasaTokens
cd TasaTokens
python3 run.py                                  # informe de los últimos 30 días
python3 run.py --days 60 --project ~/mi-proyecto
python3 run.py compare --before 2026-11-20      # ¿mejoró algo desde que cambié X?
python3 run.py compare --sessions abc123 def456 # misma tarea con y sin un cambio
python3 run.py usage --by session               # consumo por sesión, día, proyecto o modelo
python3 run.py --lang en                        # informe en inglés
```

- **Windows:** doble clic en `informe.cmd`, o `tasatokens` desde `cmd` (`.\tasatokens` en PowerShell).
- **Servidor por SSH:** copia la carpeta y ejecuta `sh remoto.sh ~/mi-proyecto`. El informe queda en `informe-remoto.txt`.

El informe sale en español si tu sistema está en español y en inglés en cualquier otro caso; `--lang es` o `--lang en` lo fuerzan.

`--project` sirve para revisar las instrucciones (`CLAUDE.md`, `AGENTS.md`), los servidores MCP y las skills de ese proyecto. El análisis de consumo usa todas tus sesiones.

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
- Las sesiones de Codex comprimidas (`.zst`) no se leen; se avisa.

## Proyectos parecidos

Hay muchas herramientas para medir el consumo (ccusage, Codeburn, tokstat, Token Meter, TokenTracker…) y algunas que también aconsejan, como [tokenomics](https://github.com/galando/tokenomics), que busca patrones de uso que desperdician tokens. TasaTokens se centra en otra pregunta: **si las herramientas de ahorro que tienes, o que piensas instalar, te compensan a ti**, con un techo calculado para cada opción y sin instalar ni modificar nada.

## Otros comandos

- `audit`: revisión detallada de instrucciones, MCP, skills, salidas grandes, relecturas y ajustes de privacidad.
- `diagnose`: estructura de tus registros, sin contenido. Útil para informar de un fallo de lectura.

## Pruebas

```bash
python3 -m unittest discover -s tests
```

Usan datos inventados; nunca leen tus registros.

---

## English

**Do token-saving tools for Claude Code and Codex actually help you? Which one would?**

TasaTokens reads your local Claude Code and Codex session logs and tells you, with your own numbers:

- where your tokens go (carried context, agent replies, tool outputs, file reads…);
- which of 20 known token-saving tools you have installed (RTK, Context Mode, Caveman, Serena, CodeGraph, Claude Mem…) and whether you actually use them;
- what to change, ranked by impact, including habits and settings (`/clear`, `/effort`, subagents, a shorter `CLAUDE.md`, your own skills, unused MCP servers).

Each recommendation comes with a **savings ceiling** computed from your logs: the most it could save you.

Read-only, no network, no dependencies (Python 3.9+ standard library). It never shows prompts, replies, code or command arguments.

```bash
git clone https://github.com/GIPDOX/TasaTokens
cd TasaTokens
python3 run.py --lang en                         # report for the last 30 days
python3 run.py --lang en --days 60 --project ~/my-project
python3 run.py --lang en compare --before 2026-11-20
```

The report is in English unless your system is set to Spanish; `--lang en` forces it. On Windows, use `tasatokens --lang en` or double-click `informe.cmd`. Optional short rules for your `CLAUDE.md`: [docs/rules.md](docs/rules.md).

## Licencia / License

MIT. Ver [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). En [docs/analisis.md](docs/analisis.md) está el análisis de las 20 herramientas del catálogo, en [docs/reglas.md](docs/reglas.md) unas reglas breves opcionales ([inglés](docs/rules.md)) y en [docs/privacidad.md](docs/privacidad.md) cómo reducir lo que Claude Code y Codex envían.
