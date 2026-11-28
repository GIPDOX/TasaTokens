"""Idioma de los textos. Se escriben en espanol dentro de _() y EN guarda su version inglesa.

N_() marca textos que se crean al cargar un modulo (categorias, catalogo) y se traducen al
mostrarlos con _(). Las pruebas comprueban que todo texto marcado tiene traduccion.
"""
import locale
import os

LANG = "es"


def detect():
    """Espanol si el sistema esta en espanol; ingles en cualquier otro caso."""
    for name in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        value = os.environ.get(name, "")
        if value and value not in ("C", "POSIX", "C.UTF-8"):
            return "es" if value.lower().startswith("es") else "en"
    try:
        current = locale.getlocale()[0] or ""
    except ValueError:
        current = ""
    return "es" if current.lower().startswith(("es", "spanish")) else "en"


def set_lang(lang):
    global LANG
    LANG = lang if lang in ("es", "en") else detect()


def _(text):
    return EN.get(text, text) if LANG == "en" else text


def N_(text):
    return text


from .i18n_en import EN  # noqa: E402
