# Análisis de 20 herramientas para gastar menos tokens en Claude Code y Codex

Fecha: 27-11-2026. Revisión estática (README, licencias y partes del código) de un clonado superficial. No se ha ejecutado ni medido ninguna herramienta.

## 1. Conclusión

**No conviene juntar los 20.** Cada herramienta añade instrucciones, definiciones de herramientas o procesos propios, y las pruebas de terceros que he encontrado no muestran ahorros grandes y repetidos con casi ninguna. Lo sensato es medir antes de instalar: eso es tasatokens.

### Lo que dicen las pruebas ajenas

**Prueba A** ([vibecoding.cz](https://www.vibecoding.cz/en/add-ons-that-promise-cheaper-claude-code-measured-on-84-runs/)): 84 ejecuciones, un proyecto TypeScript, Sonnet 5.5, 3 repeticiones por combinación. Orientativa, no concluyente.

| Herramienta | Efecto medio en coste |
|---|---|
| Caveman | +5 % |
| RTK | −4 % |
| Context Mode | −1 % (el agente no llamó a sus herramientas; añadía unos 14.500 tokens al arrancar) |
| Headroom | −2 % |

- La escritura en caché fue el 45-76 % del coste.
- Recortar `CLAUDE.md` de 67 KB a 7 KB abarató un tercio el arreglo corto. En otras tareas el resultado no fue concluyente.
- Ponytail (no está en tu lista; hace que el agente escriba menos código) ahorró 18-38 % en tres de cuatro tareas. La revisión encontró un fallo suyo que los tests no detectaron.

**Recopilación B** ([cc.bruniaux.com](https://cc.bruniaux.com/token-savings/), 30-09-2026). Mediana de cambio de coste; negativo es más barato. Varias fuentes venden productos competidores.

| Herramienta | Resultados | Mediana |
|---|---|---|
| Caveman | 6 | −7,95 % |
| code-review-graph | 1 | −8,5 % |
| CodeGraph | 1 | −7,6 % (el intervalo incluye encarecimiento) |
| Graphify | 2 | −1,15 % |
| RTK | 6 | +7,15 % |
| Headroom | 4 | +32 % |
| Context Mode | 1 estudio | +72 % y +33 % |

**Contraste** ([benchmark por componentes](https://github.com/vagkaratzas/token-consumption-benchmark/blob/main/REPORT.md)): Serena −66 %, Graphify −66 %, CodeGraph −54 %. No usa un agente real, no mide calidad y el proyecto tiene unos 30 archivos. Muestra lo que una pieza puede ahorrar si se usa, no lo que baja tu factura.

## 2. Los 20, uno a uno

"Idea" = reimplementar el concepto. "Código" = se puede copiar parte conservando licencia y atribución.

| # | Repo | Qué aprovecharía | Decisión | Licencia |
|---|---|---|---|---|
| 1 | [RTK](https://github.com/rtk-ai/rtk) | Filtros por comando; si el filtro falla, salida original; `rtk recall` recupera lo recortado | **Núcleo** (código de filtros) | Apache-2.0; `engine/` y `proxy/` BUSL-1.1, no copiar |
| 2 | [Context Mode](https://github.com/mksglu/context-mode) | Guardar la salida completa fuera del contexto y consultarla | Idea | Elastic 2.0: no copiar |
| 3 | [Caveman](https://github.com/JuliusBrussee/caveman) | Reglas de brevedad con excepciones de seguridad; compactar `CLAUDE.md` con copia | **Núcleo**, solo las reglas (su CLI envía estadísticas por defecto) | Apache-2.0 (desde 3.0.0) |
| 4 | [Headroom](https://github.com/headroomlabs-ai/headroom) | Compresión reversible de JSON y logs | Idea; sin proxy | Apache-2.0 |
| 5 | [CodeGraph](https://github.com/colbymchenry/codegraph) | Una sola herramienta MCP visible de ocho | Opcional, repos grandes | MIT |
| 6 | [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | Grafo persistente (17 herramientas) | Descartar de inicio | MIT |
| 7 | [Code Review Graph](https://github.com/tirth8205/code-review-graph) | Acotar el impacto de un cambio (30 herramientas) | Opcional, revisiones | MIT |
| 8 | [Serena](https://github.com/oraios/serena) | Navegar y editar por símbolos | Opcional, externo | App GPL-3.0; SolidLSP MIT |
| 9 | [Graphify](https://github.com/Graphify-Labs/graphify) | Grafo de código y documentos | Descartar de inicio | Apache-2.0 / MIT |
| 10 | [Understand Anything](https://github.com/Egonex-AI/Understand-Anything) | Mapa para entender un proyecto; su primer análisis gasta muchos tokens según su README | Descartar | MIT |
| 11 | [Repomix](https://github.com/yamadashy/repomix) | Árbol de tokens por archivo y presupuesto máximo | Idea para la auditoría | MIT |
| 12 | [Claude Mem](https://github.com/thedotmack/claude-mem) | Índice corto primero, detalle bajo demanda | Idea; usa un segundo agente que toma notas y tiene analítica activada por defecto | Apache-2.0 |
| 13 | [Agent Memory](https://github.com/rohitg00/agentmemory) | Búsqueda por palabras sin clave API; limpieza de secretos | Idea; requiere servidor | Apache-2.0 |
| 14 | [Beads](https://github.com/gastownhall/beads) | Tareas con dependencias | Descartar: gestiona trabajo, no ahorra tokens | MIT |
| 15 | [Planning with Files](https://github.com/OthmanAdi/planning-with-files) | Plan en disco que sobrevive a `/clear` | **Núcleo**, mucho más corto (su `SKILL.md` pesa 42 KB) | MIT |
| 16 | [ccusage](https://github.com/ccusage/ccusage) | Lectura de registros de Claude y Codex, con caché separada | **Medición** (usarlo como dependencia) | MIT |
| 17 | [Claude HUD](https://github.com/jarrodwatts/claude-hud) | Contexto usado en vivo | Opcional | MIT |
| 18 | [CodexBar](https://github.com/steipete/CodexBar) | Límites de uso; pensado para macOS, con CLI en Linux | Descartar | MIT |
| 19 | [Codeburn](https://github.com/getagentseal/codeburn) | Detecta archivos releídos, MCP sin uso y `CLAUDE.md` inflado | **Idea clave** para la auditoría | MIT |
| 20 | [ccstatusline](https://github.com/sirmalloc/ccstatusline) | Avisos de caché fría o perdida | Opcional | MIT |

### Añadidas después

| Repo | Qué es | Por qué está | Licencia |
|---|---|---|---|
| [Token Savior](https://github.com/Mibayy/token-savior) | MCP de navegación de código y memoria, con hooks opcionales que compactan salidas de Bash | Muy citado en 2026. Sus cifras son del autor: el banco de pruebas no es público y retiró una medición de agosto de 2026 en la que casi no se llamaban sus herramientas. TasaTokens lo detecta para medir tu caso. | MIT |

## 3. Por qué TasaTokens mide en vez de comprimir

La primera idea fue combinar lo mejor de estas herramientas en una sola. Al medir con sesiones reales de un usuario intensivo de Claude Code, la mayor parte del gasto era releer el contexto de sesiones muy largas, seguido de las respuestas del propio agente. Las salidas de comandos eran una parte pequeña, así que un compresor de salidas apenas podía ahorrar: lo que pesaba era la longitud de las sesiones.

Cada persona usa estos agentes de forma distinta, así que la pregunta útil no es qué herramienta es mejor, sino cuál le sirve a cada uno. TasaTokens responde a eso con los registros de cada usuario y calcula el techo de ahorro de cada opción antes de instalar nada.
