@echo off
setlocal
cd /d "%~dp0\..\.."
echo Preparando pacote Windows x64. Este processo precisa de internet.
echo O computador de construcao precisa de Python 3.13 x64 e Inno Setup 6.
set "COMPILER=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if not exist "%COMPILER%" set "COMPILER=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%COMPILER%" (
  echo Inno Setup 6 nao encontrado. Veja desktop\README.md.
  pause
  exit /b 1
)
py -3.13 desktop\windows\build.py --offline --iscc "%COMPILER%"
if errorlevel 1 (
  echo Falha na preparacao. Consulte a mensagem acima; nao distribua um pacote incompleto.
  pause
  exit /b 1
)
echo Pacote criado em dist\windows. Leve o EXE e TODOS os arquivos BIN.
pause
