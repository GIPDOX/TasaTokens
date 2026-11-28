# Privacidad al usar Claude Code y Codex

Revisado el 27-11-2026. Los ajustes cambian: compruébalo en las fuentes.

**"Privacidad total" no es posible con estos servicios:** lo que el agente lee (prompts, código, salidas) se envía al proveedor para generar la respuesta. Lo que sí puedes controlar es el entrenamiento, la retención y el tráfico accesorio.

## 1. Plan de cuenta (lo más importante para una empresa)

| Plan | Entrenamiento con tus datos |
|---|---|
| Claude Free, Pro, Max | Si activas el ajuste. Retención: 5 años si lo permites, 30 días si no |
| Claude Team, Enterprise | No, salvo que la organización lo pida. Retención estándar: 30 días |
| ChatGPT Free, Plus, Pro | Activado por defecto; se puede desactivar |
| ChatGPT Business, Enterprise | No por defecto |

- Claude: <https://claude.ai/settings/data-privacy-controls>
- ChatGPT/Codex: Settings > Data controls > "Improve the model for everyone". Revisa también los ajustes propios de Codex.
- Enviar valoraciones o `/feedback` puede compartir la conversación aunque el entrenamiento esté desactivado.

Fuente Claude: <https://code.claude.com/docs/en/data-usage>. La parte de ChatGPT viene de fuentes secundarias que citan la ayuda de OpenAI: confírmala antes de fijar una política de empresa.

## 2. Claude Code: `%USERPROFILE%\.claude\settings.json`

Añade estas claves a tu fichero (no borres lo que ya tenga):

```json
{
  "env": {
    "DISABLE_TELEMETRY": "1",
    "DISABLE_ERROR_REPORTING": "1",
    "DISABLE_FEEDBACK_COMMAND": "1",
    "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY": "1"
  }
}
```

`CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC=1` agrupa el corte del tráfico no esencial.

Efectos secundarios:

- `DISABLE_TELEMETRY` y la variable agrupada desactivan la evaluación de *feature flags*; Remote Control puede dejar de funcionar.
- En versiones antiguas, desactivar la telemetría reducía la caché de 1 hora a 5 minutos, lo que **gasta más**. Fuentes de terceros indican que se corrigió (v2.1.108 y siguientes). Actualiza y compruébalo: `tasatokens usage` muestra cuánta caché se escribe con duración de 1 h y de 5 min.
- La comprobación de dominios de WebFetch (envía solo el nombre del servidor consultado) no se apaga con la variable agrupada. Se desactiva con `skipWebFetchPreflight`, pero entonces pierdes ese filtro de seguridad; restringe antes los dominios con reglas de permisos.

## 3. Codex: `%USERPROFILE%\.codex\config.toml`

```toml
[analytics]
enabled = false

[feedback]
enabled = false
```

Si ya existen esas secciones, edítalas en vez de duplicarlas. Un exportador OpenTelemetry configurado aparte sigue activo.

Fuentes: <https://developers.openai.com/codex/config-advanced> y <https://developers.openai.com/codex/config-reference>.

## 4. Registros locales

Las sesiones se guardan en tu equipo en texto claro (Claude Code: `.claude\projects`, 30 días por defecto, ajustable con `cleanupPeriodDays`; Codex: `.codex\sessions`). Protege el equipo (cifrado de disco). tasatokens los lee sin copiarlos ni modificarlos. Si acortas su conservación, verán menos historial.
