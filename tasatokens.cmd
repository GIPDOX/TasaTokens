@echo off
setlocal
rem Se busca Python solo en el PATH, nunca en la carpeta actual.
set "PY="
for %%P in (py.exe) do set "PY=%%~$PATH:P"
if defined PY (
  "%PY%" -3 -I "%~dp0run.py" %*
  goto :fin
)
for %%P in (python.exe) do set "PY=%%~$PATH:P"
if not defined PY (
  echo No se encuentra Python en el PATH. 1>&2
  exit /b 9009
)
"%PY%" -I "%~dp0run.py" %*
:fin
exit /b %errorlevel%
