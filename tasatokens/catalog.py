"""Catalogo de herramientas de ahorro conocidas y lo que dicen las pruebas sobre ellas.

Revisado el 22-12-2026. Las cifras de pruebas ajenas son orientativas: ver docs/análisis.md.
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Tool:
    id: str
    name: str
    url: str
    kind: str          # salidas | respuesta | código | memoria | medición
    pattern: str       # se busca en nombres de MCP, plugins, skills, hooks y comandos
    targets: tuple     # categorias de salida sobre las que actua (ver analyze.CATEGORIES)
    hidden: bool       # actua por hook o proxy: su uso no aparece en los registros
    evidence: str

    def matches(self, text):
        return re.search(self.pattern, text.lower()) is not None


_GH = "https://github.com/"
TOOLS = (
    Tool("rtk", "RTK", _GH + "rtk-ai/rtk", "salidas", r"(?<![a-z0-9])rtk(?![a-z0-9])",
         ("tests", "git", "busqueda", "lectura", "logs"), True,
         "Filtra salidas de comandos. Pruebas ajenas: entre -4 % y +7 % de coste total; su contador sobreestima el ahorro."),
    Tool("context-mode", "Context Mode", _GH + "mksglu/context-mode", "salidas", r"context[-_ ]?mode",
         ("grandes",), False,
         "Saca salidas grandes del contexto. Añade ~14.500 tokens al arrancar; en una prueba el agente no usó sus herramientas."),
    Tool("headroom", "Headroom", _GH + "headroomlabs-ai/headroom", "salidas", r"headroom",
         ("grandes",), True,
         "Proxy que comprime JSON y logs. Pruebas ajenas: mediana +32 % de coste."),
    Tool("caveman", "Caveman", _GH + "JuliusBrussee/caveman", "respuesta", r"caveman",
         (), False,
         "Respuestas telegráficas. Añade ~3.800 tokens al arrancar; resultados entre -8 % y +5 %."),
    Tool("codegraph", "CodeGraph", _GH + "colbymchenry/codegraph", "codigo", r"(?<![a-z])codegraph",
         ("lectura", "busqueda"), False, "Grafo de código por MCP. Una prueba: -7,6 % con intervalo que incluye encarecer."),
    Tool("codebase-memory", "Codebase Memory MCP", _GH + "DeusData/codebase-memory-mcp", "codigo",
         r"codebase[-_ ]?memory", ("lectura", "busqueda"), False, "Grafo persistente (17 herramientas MCP). Sin pruebas de coste total."),
    Tool("code-review-graph", "Code Review Graph", _GH + "tirth8205/code-review-graph", "codigo",
         r"code[-_ ]?review[-_ ]?graph", ("lectura", "busqueda"), False, "Acota el impacto de un cambio (30 herramientas MCP). Una prueba: -8,5 %."),
    Tool("serena", "Serena", _GH + "oraios/serena", "codigo", r"(?<![a-z])serena(?![a-z])",
         ("lectura", "busqueda"), False, "Navegación por símbolos. Sin cifra general de ahorro verificada."),
    Tool("graphify", "Graphify", _GH + "Graphify-Labs/graphify", "codigo", r"graphify",
         ("lectura", "busqueda"), False, "Grafo de código y documentos. Pruebas: mediana -1 %."),
    Tool("understand-anything", "Understand Anything", _GH + "Egonex-AI/Understand-Anything", "codigo",
         r"understand[-_ ]?anything", ("lectura", "busqueda"), False, "Grafo de conocimiento; el primer análisis gasta muchos tokens."),
    Tool("repomix", "Repomix", _GH + "yamadashy/repomix", "codigo", r"repomix",
         ("lectura",), False, "Empaqueta el repo; mal configurado gasta más que leer lo justo."),
    Tool("token-savior", "Token Savior", _GH + "Mibayy/token-savior", "codigo", r"token[-_ ]?savior",
         ("lectura", "busqueda"), False,
         "MCP de navegación de código y memoria, con hooks opcionales. Sus cifras son del autor: el banco de pruebas no es público y retiró una medición en la que casi no se usaban sus herramientas."),
    Tool("claude-mem", "Claude Mem", _GH + "thedotmack/claude-mem", "memoria", r"claude[-_ ]?mem(?![a-z])",
         (), False, "Memoria entre sesiones con un segundo agente que toma notas (también consume)."),
    Tool("agentmemory", "Agent Memory", _GH + "rohitg00/agentmemory", "memoria", r"agent[-_ ]?memory",
         (), False, "Memoria persistente por MCP; requiere servidor."),
    Tool("beads", "Beads", _GH + "gastownhall/beads", "memoria", r"(?<![a-z])beads(?![a-z])",
         (), False, "Gestor de tareas para agentes; no comprime tokens."),
    Tool("planning-with-files", "Planning with Files", _GH + "OthmanAdi/planning-with-files", "memoria",
         r"planning[-_ ]?with[-_ ]?files", (), False, "Planes en Markdown; su SKILL.md pesa ~42 KB cuando se carga."),
    Tool("ccusage", "ccusage", _GH + "ccusage/ccusage", "medicion", r"ccusage", (), True, "Medición; no añade contexto."),
    Tool("claude-hud", "Claude HUD", _GH + "jarrodwatts/claude-hud", "medicion", r"claude[-_ ]?hud", (), True,
         "Muestra el contexto usado; no añade contexto."),
    Tool("ccstatusline", "ccstatusline", _GH + "sirmalloc/ccstatusline", "medicion", r"ccstatusline", (), True,
         "Barra de estado; no añade contexto."),
    Tool("codeburn", "Codeburn", _GH + "getagentseal/codeburn", "medicion", r"codeburn", (), True, "Medición; no añade contexto."),
    Tool("codexbar", "CodexBar", _GH + "steipete/CodexBar", "medicion", r"codexbar", (), True, "Medición; no añade contexto."),
)
