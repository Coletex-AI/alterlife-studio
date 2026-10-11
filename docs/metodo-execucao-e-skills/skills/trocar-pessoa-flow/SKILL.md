---
name: trocar-pessoa-flow
description: Preparar e acompanhar proposta Trocar a pessoa com Flow Omni no Dramatika, preservar intenção idempotente e deixar gasto, envio e aceite para a pessoa.
---

# Trocar a pessoa pelo Flow — proposta, não envio

Contrato: `docs/MCP.md`, seção Trocar a pessoa; `backend/src/alterlife/domain/swaps.py`, `mcp/swaps.py`; INT9 F2-37 r4 e extensão .36. Prova histórica de leitura/fechamento não certifica geração real. Na pausa vigente, nem imagem grátis é autorizada.

## Entradas

Projeto/post guiado existente; movimento com id/revisão, corte e corpo inteiro conferidos; até três pessoas, fichas aprovadas e 1–8 imagens **no total**; orientação `replace` para cada pessoa; direitos `own`, `licensed` ou `third_party`, com origem documentada. `research_only` não serve para post/troca. Confirme humano adulto/consentimento quando a origem exigir; não invente autorização de voz. Não importar movimento, abrir Google Flow ou iniciar gasto por consequência desta skill.

## Execução

1. Leia `list_influencer_posts(project_id)` e selecione o `post_id` guiado existente; leia `list_influencer_motions(project_id)`, `get_influencer_profile(entity_id)`, Biblioteca e imagens. O primeiro influencer/revisão e o movimento são os do post guiado. Se incompletos/desatualizados, registre o bloqueio e não prepare outra identidade.
2. Consulte `list_person_swaps(project_id)` antes de propor; retome a intenção existente se for a mesma. Crie **um UUID por intenção** e preserve-o no registro. Recuperação de recibo perdido usa esse UUID; não faz nova geração. Mesmo UUID com campos diferentes é conflito; refação realmente nova exige intenção e confirmação novas.
3. `propose_person_swap(project_id, agent, request)` com `request = {id, post_id, motion_id, motion_revision, people: [{entity_id, profile_revision, replace}], engine: "flow_omni", format: "source", duration: "source", resolution: "720p", keep_audio}`. Declare `keep_audio` conforme decisão de origem, sem prometer clonagem. Não enviar preço/teto como argumento MCP.
4. Confira retorno com `get_person_swap(request_id)`: proposta aguarda confirmação; pacote/prompt ficam congelados localmente. Flow conserva todo o corte (4–180 s), dividido em partes de até 10 s; continuidade só após resultado anterior. Não confunda `duration: source` com escolher duração no menu do Flow.
5. Entregue à pessoa o pedido e o destino no post/Para aprovar, incluindo estimativa **em créditos** e bloqueios. MCP não oferece confirmar/enviar/aprovar troca. Não simule humano omitindo cabeçalho ou usando a instância humana.
6. Depois de autorização separada, acompanhe apenas `get_person_swap`/`list_person_swaps`. Conferir resultado continua humano; candidato não é aprovação nem post publicado. A evidência sem gasto termina na proposta local.

## Leitura da extensão e bloqueios

Quando houver operação autorizada pelo dono, a extensão confere modelo Omni, 720p, ×1, fonte e custo fresco, e fecha menu/lista. Duração da fonte divergente, ausência de quadro nítido com rosto, custo diferente, política ou menus não fechados bloqueiam antes de enviar. Não alterar seleção de duração na edição, contornar recusa ou repetir envio incerto. Este guia não manda usar mouse/teclado, JS manual ou Genjutsu como substituto.

Registre intenção, revisões, pacote, estimativa observada, estado e decisão pendente. Não declarar Jonny/20 créditos executados: o relatório R4 comprova simulação antes do clique, não envio real.
