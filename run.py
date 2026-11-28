"""Punto de entrada. Se lanza con `python -I run.py` para no importar nada de la carpeta actual."""
import os
import sys

sys.dont_write_bytecode = True  # no deja __pycache__
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if sys.version_info < (3, 9):
    sys.exit("tasatokens necesita Python 3.9 o superior.")

from tasatokens.cli import main  # noqa: E402

sys.exit(main())
