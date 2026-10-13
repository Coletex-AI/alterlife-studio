@echo off
rem Dramatika Studio - instalacao completa (dois cliques). Instala o que falta e prepara o estudio.
rem Opcoes (repassadas ao scripts\instalar-tudo.ps1):  -SemVozLocal  -SemModelo  -SemExtensao  -SemWinget
rem   -SemGaleria  -ComInfluencersFenaky
setlocal
title Dramatika Studio - instalacao completa
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\instalar-tudo.ps1" %*
if errorlevel 1 (
  echo.
  echo A instalacao parou. Leia as mensagens acima; rodar de novo continua de onde parou.
) else (
  echo.
  echo Pronto. Para abrir o estudio: scripts\iniciar.cmd
)
pause
endlocal
