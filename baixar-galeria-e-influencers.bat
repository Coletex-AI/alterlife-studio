@echo off
rem Dramatika Studio - baixa a galeria de referencia (126 videos-base do Fenaky) e os 100 influencers do Fenaky
rem do GitHub (Release "galeria-fenaky"), com o login do GitHub do Git. Dois cliques. O que ja existe nao baixa de novo.
rem Ficam em: referencias\fenaky  e  referencias\influencers-fenaky
setlocal
title Dramatika Studio - galeria de referencia e influencers do Fenaky
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\baixar-referencias.ps1" -ComInfluencers %*
if errorlevel 1 (
  echo.
  echo O download parou. Leia as mensagens acima; rodar de novo continua.
  echo Ou baixe a mao: https://github.com/Coletex-AI/alterlife-studio/releases/tag/galeria-fenaky
) else (
  echo.
  echo Pronto. Galeria em referencias\fenaky e influencers em referencias\influencers-fenaky.
  echo No estudio: Influencers ^> galeria de videos de movimento ^> "Importar conjunto Fenaky".
)
pause
endlocal
