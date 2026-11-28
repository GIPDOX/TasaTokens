# Reglas breves (opcionales)

Texto para pegar al final de tu `CLAUDE.md` o `AGENTS.md`. Ocupa unos 200 tokens en cada sesión, así que **mide antes y después** (ver README): si no ahorra en tu trabajo, quítalo.

```markdown
## Uso eficiente del contexto
- Responde primero con el resultado. Sin introducciones ni resúmenes finales.
- Al mostrar cambios de código, enseña solo las líneas cambiadas con un poco de contexto.
- Haz solo lo pedido. Pregunta antes de añadir funciones, refactorizaciones o ficheros extra.
- En ficheros grandes, busca primero y lee solo el rango que necesitas. No releas un fichero que no ha cambiado.
- En tests y builds, usa la salida resumida del propio programa cuando exista (por ejemplo `-q`).
- Para explorar muchos ficheros, usa un subagente y trae solo las rutas y líneas relevantes.
- Nunca recortes por brevedad avisos de seguridad, errores, pasos irreversibles ni preguntas al usuario.
```

Por qué así:

- La salida que escribe el modelo pesa poco en el total; lo que más pesa es el contexto que se arrastra. Por eso las reglas insisten en leer menos y hacer solo lo pedido, más que en hablar telegráficamente.
- En la prueba independiente que resume `docs/analisis.md`, pedir respuestas muy breves no abarató el total, y pedir solo lo necesario sí.
- La última regla existe para que el ahorro nunca cueste información importante.
