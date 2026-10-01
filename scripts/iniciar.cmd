@echo off
rem Inicia o AlterLife Studio no Windows: duplo clique neste arquivo ou execute no Prompt de Comando.
rem Repasse opcoes ao start.ps1, por exemplo:  iniciar.cmd -Porta 8750 -SemNavegador
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 (
  echo.
  echo O AlterLife Studio encerrou com erro. Leia as mensagens acima.
  pause
)
endlocal
