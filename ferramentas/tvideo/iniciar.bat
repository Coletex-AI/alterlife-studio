@echo off
setlocal
cd /d "%~dp0"
title TVideo - Dashboard Studio

echo ========================================================
echo                 TVideo - Studio Dashboard
echo ========================================================
echo.

where python >nul 2>nul
if errorlevel 1 goto NO_PYTHON

if exist "%~dp0.venv\Scripts\python.exe" goto RUN_DASHBOARD

echo [1/3] Criando ambiente virtual .venv...
python -m venv "%~dp0.venv"
if errorlevel 1 goto VENV_ERROR

echo [2/3] Instalando dependencias do TVideo...
call "%~dp0.venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -e ".[api,web]"
pip install plotly

if not exist "%~dp0data\downloads" mkdir "%~dp0data\downloads"
if not exist "%~dp0data\transcripts" mkdir "%~dp0data\transcripts"
if not exist "%~dp0data\chromadb" mkdir "%~dp0data\chromadb"
if not exist "%~dp0data\cache" mkdir "%~dp0data\cache"
if not exist "%~dp0data\frames" mkdir "%~dp0data\frames"

:RUN_DASHBOARD
call "%~dp0.venv\Scripts\activate.bat"

curl -s http://localhost:11434/api/tags >nul 2>nul
if not errorlevel 1 goto OLLAMA_OK

echo [Ollama] Servico nao detectado em localhost:11434. Inicializando...
where ollama >nul 2>nul
if not errorlevel 1 start "" /b ollama serve & goto WAIT_OLLAMA
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" start "" /b "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" serve & goto WAIT_OLLAMA
echo [AVISO] Executavel do Ollama nao encontrado no PATH nem em AppData.
goto OLLAMA_OK

:WAIT_OLLAMA
timeout /t 3 /nobreak >nul

:OLLAMA_OK
set STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
set STREAMLIT_SERVER_HEADLESS=false

echo [3/3] Iniciando TVideo Dashboard na porta 8501...
echo.
echo ========================================================
echo   O navegador sera aberto automaticamente em:
echo   http://localhost:8501
echo ========================================================
echo.

"%~dp0.venv\Scripts\python.exe" -m streamlit run "%~dp0tvideo\dashboard.py" --server.port 8501 --server.address localhost
goto END

:NO_PYTHON
echo [ERRO] Python nao foi encontrado no sistema.
echo Instale o Python 3.11 ou superior: https://www.python.org/downloads/
echo Marque a opcao "Add python.exe to PATH" durante a instalacao.
pause
exit /b 1

:VENV_ERROR
echo [ERRO] Falha ao criar ambiente virtual .venv.
pause
exit /b 1

:END
pause
