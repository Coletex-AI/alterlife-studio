-- AlterLife Studio — migração 0012 (onde termina a fala de um vídeo gerado).
-- Só acrescenta uma coluna. Medida ao importar (FFmpeg silencedetect): quando a última fala termina depois do fim do
-- bloco, a montagem avisa em vez de cortar a frase em silêncio. Nula = não medida (sem áudio, sem FFmpeg ou antiga).

ALTER TABLE generation_results ADD COLUMN speech_end_us INTEGER;
