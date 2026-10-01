# Falha real na extração do último frame — 885f8c4

Reproduzido no Windows em 2026-10-01. Projeto Bebe tomate, ID 339ac3ee-5440-4b15-aa44-4c1d4ecaa718. Job 50f2b890-6b86-4a5d-adb3-3528d1873ad6. Não foi retomado, alterado nem recriado nesta investigação.

Download, registro, áudio, transcrição, scan e blocos constam como done no banco. Frames falhou com: O FFmpeg não extraiu o frame de 378.200 s.

ffprobe da mídia original: vídeo H.264, início 0, 30 fps, duração 378,200000 s e 11346 quadros. Áudio dura 378,181950 s. Neste caso não é cauda de áudio maior que vídeo.

Reprodução com as saídas guardadas do job:

- select_frames gera time_us=378199999, motivo "depois da mudança em 378,10 s". A proteção usa duration_us - 1.
- snap_to_frame(378199999, '30') retorna 378200000: o arredondamento ao quadro mais próximo ultrapassa o intervalo válido da mídia.
- FFmpeg com -ss 378.200000 não gera JPEG, retorno 4294967274 no Windows.
- Mesmo arquivo/comando, mudando apenas -ss para 378.166667: retorno 0, JPEG válido com 3681 bytes.

Fontes: backend/src/alterlife/analysis/frames.py, add; backend/src/alterlife/analysis/visual.py, snap_to_frame/extract_frames. A validação de seleção anterior ao snap não protege o instante efetivamente extraído.

## Correção solicitada

Escrever regressão que falhe na versão entregue e corrigir a escolha/normalização de frames para nunca solicitar o fim exclusivo nem um instante posterior ao último quadro decodificável. Tratar também as outras fontes de candidatos perto do fim. Não mudar simplesmente o timestamp registrado sem corresponder ao quadro extraído; manter medidas e proveniência coerentes.

Verificar CFR, taxa fracionária, vídeos curtos e mídia cuja duração do contêiner/áudio seja maior que a trilha de vídeo. Quando não houver quadro, distinguir limite temporal de erro real de decodificação; não ocultar falhas nem reutilizar imagem incorreta como se fosse do instante pedido.

Preservar os passos concluídos e permitir Retomar o MESMO job após atualizar, sem baixar/transcrever novamente. Conferir também a reapresentação correta do projeto já registrado: jobs.project_id está null neste job, embora register.output_json contenha o project_id. Avaliar esse ponto separadamente; não é a causa confirmada da extração.

Incluir esta correção junto às pendências já enviadas (isolamento do cache de modelos e texto da comparação de falas). Manter branch de entrega, sem force push. Não iniciar etapa 4. Registrar testes executados e o que ainda exige retomar no Windows.
