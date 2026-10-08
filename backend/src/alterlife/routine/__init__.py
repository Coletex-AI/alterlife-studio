"""Rotina por cena v1: a cadeia de uma cena (e de um lote) sobre as rotas que já existem no estúdio.

pacote → conferência do texto exato → fila (leitura recente, início) → acompanhamento → recuperação → importação →
material de revisão do resultado EXATO da tentativa (R1d). Para só por exceção (escolha, divergência, recusa, conflito,
teto de créditos), devolvendo motivo e dados ao agente. Nunca aprova nada: decisões continuam do agente ou de Coletex.
Retoma sem reenviar: antes de cada efeito, consulta se ele já aconteceu. Cada etapa grava início, fim, ator, tipo de
espera e os ids da cadeia em JSON (telemetria leve), na pasta ``rotina/`` do projeto.

Uso: ``python -m alterlife.routine`` (CLI, fala com a instância do estúdio por HTTP) e a ferramenta MCP de leitura
``get_scene_routine``.
"""
