@echo off
cd /d "%~dp0"
echo Este assistente prepara as ferramentas e constroi o instalador no Windows.
echo Precisa de internet e espaco livre para o pacote, downloads e modelos.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0preparar.ps1"
if errorlevel 1 echo A preparacao falhou. Veja a mensagem acima e nao distribua o pacote incompleto.
pause
