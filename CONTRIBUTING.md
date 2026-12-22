# Contribuir / Contributing

Gracias por echar una mano. TasaTokens tiene tres reglas que no se negocian:

1. **Solo lectura.** No escribe ficheros, no cambia configuraciones y no se conecta a la red. `tests/test_privacy.py` lo comprueba.
2. **Sin dependencias.** Solo la biblioteca estándar de Python 3.9+.
3. **Nada privado en el repo.** Ni registros reales, ni cifras de nadie, ni claves. Las pruebas usan datos inventados (`tests/fixtures.py`).

## Cómo trabajar

```bash
git clone https://github.com/GIPDOX/TasaTokens && cd TasaTokens
python -m unittest discover -s tests
python -m tasatokens --project .
```

- Los textos del informe están en español dentro de `_()`; añade su traducción en `tasatokens/i18n_en.py` (`tests/test_i18n.py` avisa si falta alguna).
- Para añadir una herramienta al catálogo, edita `tasatokens/catalog.py`: nombre, patrón con el que aparece, en qué salidas actúa y qué dicen las pruebas, sin exagerar.
- Un cambio por commit, con un mensaje que diga qué hace.

---

Thanks for helping. Three non-negotiable rules: **read-only** (no writes, no config changes, no network; checked by `tests/test_privacy.py`), **no dependencies** (Python 3.9+ standard library only) and **nothing private in the repo** (no real logs, figures or keys; tests use made-up data). Report strings are Spanish inside `_()`, with English in `tasatokens/i18n_en.py`. New catalog tools go in `tasatokens/catalog.py`.
