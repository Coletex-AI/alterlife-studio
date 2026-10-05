# Consolidação da main e política de integração

Direção de Coletex, 05/10/2026: validar e integrar o que já foi aprovado ao principal antes de abrir outra branch de implementação. Uma entrega aceita não deve permanecer indefinidamente num ramo de avaliação.

## Consolidação local executada por Codex

- A instalação principal já usava a branch `claude/brave-fermat-zuqffm`, com o código das entregas aprovadas. A branch Git `main` ainda apontava ao pacote inicial `c598698`.
- `main` avançada por fast-forward até `51f12ac`, sem conflito nem reescrita de commits; checkout principal agora na `main`.
- Confirmado que a árvore integrada é exatamente a testada: `07e98aeef36ddb5b1f696bde38e271e48d9dd7d6`.
- Ficha dramática já integrada por `50d5014`; nenhum commit exclusivo ficou naquele ramo.
- Ramos locais `claude/ficha-dramatica` e `claude/brave-fermat-zuqffm` encerrados, após confirmar sua inclusão na `main`.
- A cópia em `worktrees/ficha-dramatica` permanece no mesmo commit `862975c`, agora com HEAD fixo, sem branch ativa. Nenhum arquivo ou dado de avaliação foi removido. Outros worktrees já sem branch foram preservados.
- Referências locais de recuperação: tags `archive/main-antes-consolidacao-20261005` e `archive/entrega-validada-51f12ac`.
- Nenhuma migração executada, nenhum dado ou aprovação transferidos nesta consolidação. O SQL autoral continua só no documento, sem arquivo de migração 0033.
- Nenhum push, publicação ou ação no Flow.

## Validação executada

- Backend: **733 passaram, 1 pulado e 1 falha esperada** já documentados; dados de teste descartáveis.
- Frontend: **305 passaram**, typecheck e build concluídos. Avisos existentes sobre `scrollTo` e tamanho do bundle não impediram o resultado.
- Painel da extensão: **26 passaram**.
- Primeiro ensaio do backend interrompido após falhas de mídia; diagnóstico reproduzido com `-x`: FFmpeg do miniconda não possui `libx264`. Usado o FFmpeg já instalado via Chocolatey apenas no PATH dos comandos de teste; os 12 testes da área e depois a suíte inteira passaram. Nenhuma dependência foi instalada ou configuração global alterada. O `alterlife.toml` já aponta para o FFmpeg correto do estúdio.
- Ruff 0.16.9: **32 apontamentos preexistentes**, não corrigidos nesta consolidação. Código e testes de backend/frontend/scripts/extensão não mudaram entre `50d5014` e `51f12ac`. Não declarar Ruff limpo nem atribuir essas pendências aos documentos recentes; registrar e tratar em recorte próprio.

## Regra para as próximas entregas

1. Conferir estado do principal e trabalhos existentes antes de abrir outro ramo.
2. Definir o recorte e a autorização aplicável; isolar implementação quando necessário.
3. Validar na cópia, apresentar resultado e registrar o aceite.
4. Com o aceite da entrega, integrar localmente à `main`, conferir resultado e encerrar o ramo integrado. Esta autorização geral dispensa repetir a pergunta sobre a mesma integração local aprovada.
5. Preservar histórico, backups, dados e evidências. Integração de código não substitui transferência controlada de dados da cópia ao principal.
6. Só então abrir outro ramo de implementação. Pendências reais ficam nomeadas, com próximo passo; não chamar uma proposta de funcionalidade entregue.

Escopos de geração, créditos, chamadas de API, publicação e dados ainda não aprovados não são ampliados por essa regra. A Fase 1 autoral e D-P2/D-P2b/D-P3 continuam sem decisão; R-1/R-2 pendentes. Documentos dessas propostas estão na `main` com seus estados preservados; nenhum código autoral entrou em funcionamento.

## Local, remoto e atualização

`main` local está consolidada; `origin/main` ainda representa o pacote inicial. O antigo ramo remoto de entrega também não foi alterado. Publicar commits exige decisão própria, mantida pendente neste trabalho.

`scripts/start.ps1` usa o checkout atual e continua sendo o caminho para abrir o estúdio principal. O `baixar-ou-atualizar.bat` ainda seleciona a antiga branch remota de entrega: na etapa de publicação, atualizar seu destino para `main` e verificar o percurso de atualização. Não apontá-lo prematuramente para um `origin/main` antigo nem usá-lo para voltar a um ramo de desenvolvimento encerrado.

## Plano autoral revisado

Parecer externo: `entrega-claude/REVISAO-PLANO-AUTORAL-51f12ac-2026-10-05.md`. SQL com `line_key` ensaiado somente em memória, 70 tabelas preservadas, 236 cenas/430 falas e zero erros de chaves estrangeiras. Antes da implementação, corrigir A1 (bloqueio de excesso de referências em Elementos) e explicitar A2 (gravação/comparação de revisão de conteúdo após deslocamentos, cobrindo todos os textos enviados). Método registrado em `docs/metodo-execucao-e-skills/`; E1 não executado, galeria futura.
