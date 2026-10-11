---
name: ficha-influencer-automatica
description: Preencher ficha de influencer ou aparência por pedido MCP na INT9/INT10, conservar fontes e campos humanos e entregar rascunho, nunca aprovação.
---

# Ficha automática do influencer

Revisão versionada da skill existente em `estudio/skills-dramatika/ficha-influencer-automatica/SKILL.md`; contrato conferido na base `b078dea`. Não instalada no executor externo. Entrada: pedido assumido conforme [atender-pedidos](../atender-pedidos/SKILL.md).

1. `get_influencer_profile(entity_id=target_id)`: leia `project_id`, a revisão mais nova (`current`), `options`, `current_sources`, mudanças e bloqueios. `list_references(project_id)` lê a Biblioteca. Preserve os campos humanos e a identidade existentes; não altere nem aprove cadastro, variantes ou imagens.
2. Havendo imagem, receba-a com `get_reference_image(asset.id)` antes de escrever aparência observada. Em `influencer_appearance`, resolva o `reference_id` pedido nas referências da entidade e use seu `asset.id`; `reference_id` e id do arquivo não são intercambiáveis. Imagem deve continuar aprovada. Sem imagem, descreva aparência como **direção proposta**, não como vista.
3. Preencha `fields`: `handle`, `adult_age` explicitamente adulta, `persona`, `niche`, `language`, três `catchphrases`, `signature_dance`, `recurring_bit`, `limits`, `face`, `hair`, `beard`, `skin`, `body`, `signature_trait`, `voice`, `voice_rights`, `disclosure` explícito de personagem virtual com IA. Sem direito de voz registrado: `voice = "sem fala"`, `voice_rights = "sem clonagem de voz; sem voz de pessoa real"`. Não invente direitos, consentimento ou imagem.
4. Pedido de aparência preserva persona, nicho, bordões e assinaturas; completa só a aparência conferida. Em `look`, mantenha `variant_id` compatível, vincule a imagem em `master_reference_id` e conserve `views` compatíveis. Selecione em `sources_read` as fontes atuais de identidade, variante escolhida e cada imagem usada, com revisão/estado/decisão exatamente lidos. Não fabrique estado aprovado.
5. `propose_influencer_profile(entity_id, agent, expected_revision, fields, look, sources_read, note)`: `expected_revision` é a mais nova lida, zero apenas se sem ficha. Use `note` para o pedido, o que foi observado/proposto e limites de voz. O retorno é resumo com `revision` e `status`, não a ficha inteira.
6. Confira por nova leitura a revisão gravada e a Biblioteca preservada. Conclua com `complete_agent_request(request_id, result_ref="<entity_id>:<revision>", agent)`; confira listagem e destino **Influencers → Ficha**. O cancelamento entre proposta e conclusão é respeitado; o rascunho preservado não dá direito de reabrir pedido.

## Atualidade de fontes (T42 na INT10)

Aprovar fonte antes pendente **na mesma revisão** não invalida a ficha só por mudar a decisão/estado (`approved_in_place`). Nova revisão, recusa, retirada e decisão refeita sobre fonte já decidida continuam sendo mudanças. Não retire aprovação ou reproponha automaticamente só para esconder aviso. Conflito na gravação exige nova leitura das fontes.

## Saída e limites

Ficha `draft`, autor agente, pedido `respondido`, Biblioteca sem mudanças do executor. Fontes pendentes continuam pendentes e a pessoa decide. Não invocar geração visual, Flow, API paga ou aprovação automática. O atendente A01 já pode atender pedidos, mas iniciar esse serviço é outra autorização; esta skill não inicia processo, conta ou modelo.
