# Piloto operacional — AlterLife Studio

Referência: https://www.tiktok.com/@watch_dashcam/video/7647297738756967710  
Importação e análise executadas em 30/09/2026; entrega conferida e finalizada em 01/10/2026.  
Pasta: C:\Users\Coletex\Desktop\AlterLife Studio\pilotos\7647297738756967710

## Resultado

O fluxo referência → download local → transcrição local → frames observados → storyboard revisável foi executado neste vídeo. O teste confirma a viabilidade operacional desses passos com as ferramentas disponíveis, sem validar ainda um aplicativo integrado ou um detector confiável de todos os planos.

| Etapa | Evidência | Resultado |
|---|---|---|
| Importação | download_result.json e referencia.mp4 | Download público pelo wrapper vtower.downloader.baixar; sem cookies/login. yt-dlp 2026.08.19. Arquivo de 5.159.930 bytes. |
| Identificação técnica | media.json | 69,4 s; 576 × 1024; 30 fps; vídeo HEVC e áudio AAC; SHA-256 registrado. |
| Transcrição | transcricao_whisper.json, .txt e .srt | Função transcribe_audio do TVideo, Whisper base já disponível localmente, CUDA; inglês detectado; 31 segmentos. Modo offline para o modelo. |
| Extração visual | frames.json e frames/ | 35 frames a cada 2 s, de 0 a 68 s, extraídos com PyAV/Pillow disponíveis no ambiente do TVideo. |
| Inspeção visual | grid_01.jpg e grid_02.jpg | Os 35 frames foram inspecionados nas duas grades; storyboard_grid.jpg reúne 12 candidatos representativos. |
| Mapeamento | storyboard.md e storyboard.json | 12 blocos editoriais cobrindo 0–69,4 s, com falas sobrepostas ao intervalo, descrição visual, interpretação narrativa e incertezas. |
| Revisão | revisao.html | Documento local com frames, falas e vídeo; clicar no frame busca o início do bloco. Renderização/interação em navegador não verificada. |
| Verificação final | verificacao.json | Hash do vídeo conferido, 35 imagens legíveis, 31 intervalos de fala válidos, 12 blocos contínuos e três grids legíveis. Grid resumido também inspecionado visualmente. |

## Conteúdo efetivamente observado

A referência apresenta personagens em forma de números: uma figura verde semelhante ao 6 e uma dourada semelhante ao 7. Um cartaz WANTED exibe uma figura esguia e recompensa de $6.7 million. O 7 menciona enriquecer, compra/transporta frascos e prepara uma bebida. A figura verde recebe o copo e aparece depois esguia, de vestido preto. O fecho retoma o cartaz e a expectativa de dinheiro.

Essa leitura combina frames observados com falas automáticas. A intenção de explorar a recompensa é uma inferência narrativa; o vídeo amostrado não mostra captura, denúncia nem pagamento. O título CARTAZ DISFARCE do Notion não foi usado como substituto da mídia.

## Limitações e pontos para revisão humana

- **As 12 unidades são agrupamentos editoriais aproximados.** Não representam uma contagem comprovada dos planos, das cenas de geração ou das imagens-âncora originais.
- **Os frames são candidatos observados no vídeo final.** Não foi recuperado nenhum arquivo original de geração, prompt, seed ou referência usada pelo autor.
- **A transcrição preserva a saída automática em inglês.** Não foi realizada revisão auditiva integral, diarização, alinhamento por palavra ou validação de exatidão. Risos presentes nas legendas visuais não aparecem em todos os segmentos do Whisper.
- **A inspeção foi feita sobre frames amostrados.** Não houve avaliação audiovisual contínua; ações rápidas, movimentos e transições entre amostras podem ter sido perdidos.
- Segmentos que atravessam os limites editoriais aparecem em dois blocos. Isso serve à revisão; o JSON/SRT da transcrição é a fonte única, sem duplicação para montagem.
- O extrator visual nativo do TVideo não pôde ser usado: falta cv2 no ambiente virtual. Foi usado o decodificador PyAV já instalado, sem modificar o TVideo.
- O teste de detecção do FFmpeg com limiares 0,25 e 0,08 retornou zero frames selecionados. Os logs foram preservados; esse resultado não prova ausência de cortes e não foi usado para certificar os limites.
- cortes_candidatos.json contém os maiores valores de diferença visual medidos com PyAV, com espaçamento mínimo de 0,7 s. Movimento, legenda e expressão facial também alteram essa métrica; os candidatos não são cortes confirmados.
- A página de revisão referencia o arquivo HEVC original. A reprodução depende do suporte do navegador; se necessário, usar um reprodutor local. Não foi criada uma cópia de compatibilidade neste teste.
- Visualizações, curtidas, comentários e data de publicação do TikTok não foram coletados. A análise não avalia desempenho ou viralidade.

## Escopo e custo

Os scripts e resultados do piloto ficam nesta subpasta. Não foram feitas alterações intencionais nos projetos vTower/TVideo. Nenhuma API paga adicional foi chamada; não houve geração no Google Flow, consumo de créditos de geração, automação da extensão ELTON-FLOW nem montagem/publicação no CapCut. O original mantém seu áudio para referência futura.

Este trabalho é um experimento de planejamento. Não implementa nem autoriza o aplicativo completo.

## Próximos passos

1. Assistir ao original com o storyboard aberto e corrigir falas, interlocutores e tempos; conferir especialmente ingestão da bebida, transformação e risos.
2. Refinar as divisões de planos e escolher frames que melhor expressem ação, composição e continuidade. Aprovar manualmente cada bloco no storyboard.
3. Depois da aprovação, definir a adaptação desejada, o elenco e a identidade visual. Os prompts futuros devem partir dessa decisão humana.
4. Em uma etapa futura autorizada, usar a extensão ELTON-FLOW-v1.5.3 para geração e montar no CapCut, preservando as falas aprovadas e sua sincronização.

## Arquivos para começar

- revisao.html — consulta com vídeo, frames e falas.
- storyboard.md — storyboard completo para leitura e comentários.
- storyboard_grid.jpg — resumo visual dos 12 blocos.
- transcricao_whisper.srt — falas com intervalos, ainda automáticas.
- storyboard.json — estrutura para uma eventual integração futura.
- referencia.mp4 — vídeo original baixado, com áudio.
