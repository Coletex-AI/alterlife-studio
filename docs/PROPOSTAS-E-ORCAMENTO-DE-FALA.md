# Orçamento de fala e propostas estritas — F2-39

## Orçamento editorial por cena

A regra é `palavras <= floor(duração_em_segundos × speech_rate)`. A duração é a planejada da cena, não a soma das janelas das falas nem a duração medida do vídeo. Todas as falas da cena entram no total. Cena sem fala tem zero palavras; igualdade com o máximo passa.

- Padrão por projeto: **2,5 palavras/s**. Persistido em `projects.speech_rate`, migração `0045_orcamento_de_fala.sql`.
- Taxa positiva e finita, até 10 palavras/s, em passos de 0,01. O projeto vazio/autoral permite salvar o ritmo no Roteiro; qualquer projeto permite configurar pelo contrato de criação/edição abaixo.
- Contagem: palavras/números separados por pontuação/espaço; hífen e apóstrofo internos contam como parte da palavra (`guarda-chuva`, `d’água`). Pontuação isolada não conta.
- No autoral, contam somente `lines[].text`. Na produção, contam as falas entre aspas curvas ou duplas; no formato sem aspas, retiram-se o locutor antes de `:` e indicações entre parênteses/colchetes. Linhas de idioma (`Falas em …`) e de ausência de fala (`Sem fala…`) não contam. Escrever instruções fora das aspas evita tratá-las como texto falado.
- O Roteiro avisa em cada cena acima do máximo, inclusive durante a edição autoral local. **O aviso não impede editar, propor ou aprovar.** Salvar o ritmo preserva o rascunho não enviado.
- `GET /api/flow-exports/{id}/check` confere o diálogo e a duração da revisão exportada, com a taxa atual do projeto. O item `orcamento_fala` vira **`impedimento`** se houver excesso; prevalece sobre `diverge`, `falta` e `ok`. Pacotes de imagem não recebem essa verificação.
- MCP `check_flow_export(export_id, item_code?, video_mode?)` devolve o mesmo resultado da API. Não cria pacote, fila ou envio. Trata-se da conferência pedida, não de uma nova trava de geração.
- A mensagem compartilhada é, por exemplo: **“Cena 1: 24 palavras em 8 s; máximo 20. Corte 4 palavras.”** Não é medição de áudio, garantia de pronúncia nem limite confirmado do provedor.

### Configurar pela API

Criação: `POST /api/projects` com `{"name":"Ensaio","speech_rate":3.0}`.
Edição: `PATCH /api/projects/{id}` com `{"expected_revision":N,"patch":{"speech_rate":3.0}}`.
A edição registra histórico e exige a revisão atual do projeto; conflito não grava. Não modifica as revisões do roteiro nem as aprovações. Reabrir o Roteiro ou conferir novamente um pacote usa a taxa salva.

### Calibração sem geração

Os textos de produção exportados dos episódios 1–6 de *A Herança do Seu Abacaxi*, escolhendo a maior revisão arquivada por cena e preservando os arquivos, deram:

| Episódio | Cenas | Acima de 2,5 palavras/s | Acima de 3,0 palavras/s |
|---|---:|---:|---:|
| 1 | 12 | 0 | 0 |
| 2 | 12 | 0 | 0 |
| 3 | 12 | 0 | 0 |
| 4 | 12 | 0 | 0 |
| 5 | 15 | 0 | 0 |
| 6 | 15 | 0 | 0 |
| **Total** | **78** | **0** | **0** |

Maior taxa textual observada: **1,875 palavras/s**; maior fala total: 15 palavras. As duas taxas passam o corpus, portanto ele **não distingue empiricamente** qual delas é melhor. Escolha: 2,5 como estimativa editorial mais conservadora, configurável quando o projeto pedir outro ritmo. Os registros de aprovação são históricos; não houve leitura do banco real, escuta de áudio ou geração para essa calibração. Exportações dos episódios 5–6 incluem preparação aprovada, não prova de vídeos gerados.

## Contratos estritos para agentes

Os objetos de entrada recusam propriedades desconhecidas; os erros nomeiam a chave e seu caminho. Isso inclui raiz do argumento MCP, história, cena, fala, campos de produção, fontes, planos de edição e entradas das demais propostas. As validações semânticas já existentes continuam valendo: revisão, fontes, vínculos, tempos e permissões não são substituídos pelo JSON Schema.

- `alterlife.prompt_proposal/1` continua sendo o formato dos arquivos de proposta de produção. O esquema publicado fecha raiz, itens e `fields`.
- As fontes devolvidas pelo Estúdio podem ser reenviadas com os metadados conhecidos: `label`, `state_label` e, nas fontes da ficha dramática, `position`. Não se abre `extra=ignore` para aceitar outros campos.
- Planos antigos de `editor_pro.py` com `fonte`, `nome` ou `musica.arquivo` são **incompatíveis**. Converter para `fonte_id` e `musica.trilha_id`, removendo os campos externos antes de enviar; não há descarte silencioso nem alias de compatibilidade.
- Em `propose_edit_draft.changes`, omitir preserva um valor e `null` o remove, como no contrato anterior. O plano completo continua exigindo suas restrições e campos obrigatórios.
- Argumentos como `ready` não existem nas propostas MCP; agora são recusados em vez de ignorados pelo SDK. Nenhuma permissão de aprovação foi acrescentada.

### JSON Schemas

Arquivos em [`schemas/`](schemas/), JSON Schema draft 2020-12. Os nomes sem prefixo são envelopes de entrada do domínio/API:

| Arquivo | Contrato |
|---|---|
| [`authored-script.json`](schemas/authored-script.json) | Proposta de roteiro autoral |
| [`prompt-proposal.json`](schemas/prompt-proposal.json) | Arquivo `alterlife.prompt_proposal/1` |
| [`narrative-reading.json`](schemas/narrative-reading.json) | Leitura narrativa |
| [`character-profile.json`](schemas/character-profile.json) | Ficha dramática |
| [`story-synopsis.json`](schemas/story-synopsis.json) | Sinopse |
| [`edit-plan.json`](schemas/edit-plan.json) | Plano completo de edição |
| [`edit-review.json`](schemas/edit-review.json) | Revisão da edição |
| [`influencer-profile.json`](schemas/influencer-profile.json) | Ficha de influencer |
| [`influencer-post.json`](schemas/influencer-post.json) | Post de influencer |
| [`person-swap.json`](schemas/person-swap.json) | Troca de pessoa |
| [`publication-draft.json`](schemas/publication-draft.json) | Rascunho de publicação |
| [`publication-slot.json`](schemas/publication-slot.json) | Planejamento de publicação |
| [`publication-agenda.json`](schemas/publication-agenda.json) | Preenchimento da agenda |

`mcp-<nome_da_ferramenta>.json` publica os argumentos da ferramenta correspondente, incluindo cada proposta e as consultas. Exemplos: [`mcp-propose_authored_script.json`](schemas/mcp-propose_authored_script.json), [`mcp-propose_prompt_revision.json`](schemas/mcp-propose_prompt_revision.json), [`mcp-propose_edit_draft.json`](schemas/mcp-propose_edit_draft.json) e [`mcp-check_flow_export.json`](schemas/mcp-check_flow_export.json). Todos os objetos publicados estão fechados por `additionalProperties: false`.

Regenerar a partir de `backend`, com o ambiente Python do Estúdio:

```text
PYTHONPATH=src python -m alterlife.mcp.export_schemas
```

O comando só registra os modelos/ferramentas para extrair seus schemas; não abre nem migra banco, não inicia serviço e não envia nada. A integração com o gerenciador interno do SDK fica concentrada em `mcp/inputs.py` e é exercitada pelo protocolo MCP, incluindo recusas sem alteração de histórico.
