"""Rotina por cena: a cadeia de uma cena (e de um lote) sobre as rotas que já existem no estúdio.

escolha padrão das imagens do vídeo (cena sem escolha) → pacote → quadro A aprovado agora e com a identidade de cada
personagem conferida (F2-24) → conferência do produto → fila (leitura recente, início) → acompanhamento → recuperação
→ importação → material de revisão do resultado EXATO da tentativa (R1d). Para só por exceção (escolha, quadro,
identidade, divergência, recusa, conflito, teto de créditos), devolvendo motivo e dados ao agente. Só aprova a revisão
do roteiro que ela mesma cria ao aplicar a escolha padrão, com delegação válida de ``prompt_cena``.
Identidade, finais e gasto continuam humanos; a rotina identificada como agente não confirma início/reenvio.
Cada pedido leva o agente (``--agente``, cabeçalho ``X-Alterlife-Agente``).
Retoma sem reenviar: antes de cada efeito, consulta se ele já aconteceu. Cada etapa grava início, fim, ator, tipo de
espera e os ids da cadeia em JSON (telemetria leve), na pasta ``rotina/`` do projeto.

Uso: ``python -m alterlife.routine`` (CLI, fala com a instância do estúdio por HTTP) e a ferramenta MCP de leitura
``get_scene_routine``.
"""
