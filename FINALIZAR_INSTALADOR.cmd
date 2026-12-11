@echo off
setlocal
cd /d "%~dp0"
echo Finalizar instalador usando arquivos ja preparados. Nenhum download sera feito.
set "AAL_PYTHON=%LOCALAPPDATA%\AssistenteAcademicoBuild\python\python.exe"
if not exist "%AAL_PYTHON%" set "AAL_PYTHON=%~dp0dist\windows\payload-offline\runtime\python.exe"
set "AAL_ISCC=%LOCALAPPDATA%\AssistenteAcademicoBuild\inno\ISCC.exe"
if not exist "%AAL_ISCC%" set "AAL_ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%AAL_ISCC%" set "AAL_ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%AAL_PYTHON%" (
  echo Python privado nao encontrado. Execute a preparacao inicial primeiro.
  pause
  exit /b 1
)
if not exist "%AAL_ISCC%" (
  echo Compilador Inno Setup nao encontrado. Execute a preparacao inicial primeiro.
  pause
  exit /b 1
)
"%AAL_PYTHON%" desktop\windows\build.py --offline --compile-only --iscc "%AAL_ISCC%"
if errorlevel 1 (
  echo A compilacao nao foi concluida. Envie as ultimas linhas da mensagem.
  pause
  exit /b 1
)
echo Instalador pronto em dist\windows. Copie o EXE e TODOS os arquivos BIN.
pause
