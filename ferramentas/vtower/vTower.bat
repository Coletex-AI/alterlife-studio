@echo off
REM Atalho do vTower: sobe o servidor e abre o navegador.
REM Pode ser duplo-clicado, ou fixado na barra de tarefas.

cd /d "%~dp0"

if not exist ".venv\Scripts\vtower.exe" (
    echo.
    echo   O ambiente nao esta instalado.
    echo   Rode uma vez:  python -m venv .venv ^&^& .venv\Scripts\pip install -e ".[dev]"
    echo.
    pause
    exit /b 1
)

echo.
echo   vTower em http://127.0.0.1:8765
echo   Feche esta janela para parar.
echo.

REM Abre o navegador depois de um instante, com o servidor ja de pe.
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8765"

.venv\Scripts\vtower.exe servir
