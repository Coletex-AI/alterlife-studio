# Reconciliação do plano consolidado com o código (02/10/2026, noite)

Plano: `entrega-claude/PLANO-CONSOLIDADO-ALTERLIFE-2026-10-02.md` (o arquivo é de 15:34; o código abaixo é posterior).
A coluna "Estado" vem do código e dos testes desta data, não do plano. "Testado" quer dizer teste automatizado ou
ensaio real registrado no STATUS.

## Rodada 0 e rodada 1 — material exportado fiel e perfil Omni

| Item do plano | Estado no código | Onde |
| --- | --- | --- |
| Limite por operação/modelo; não truncar em silêncio | **Feito e testado** (imagem 3; Omni 4 confirmadas; Veo 3; avisos) | `domain/flow_capabilities.py`, `production/flow.py`, `production/queue.py` |
| Escolha automática por importância narrativa; objeto indispensável não some | **Feito e testado** (essenciais primeiro, no começo do texto) | `prompts/flow_refs.py`, `prompts/template.py` |
| Texto exato da revisão + referências ordenadas + hashes + perfil no pacote | **Feito e testado** (byte a byte no `211a4b`) | `production/flow.py` (manifesto) |
| Eliminar arquivo paralelo | **Feito** (regra + `SUPERADO.md`) | entregas, STATUS |
| Escrita no cartaz × legendas | **Feito** (texto da cena em pt-BR; sem legenda) | fichas e prompts do ensaio |
| Duração gerada × trecho usado; fala além do trecho | **Feito e testado** (fim da fala por energia; `speech_cut`) | `production/flow.py`, `timeline/service.py` |
| Modo adaptação sem recorte do original | **Feito e testado** | `production/flow.py` |
| Prompt de asset → imagem → Biblioteca (rodada 3, item 42) | **Feito e testado com mídia real** (pacotes de imagem, edição de aparência, retrato) | `library/asset_prompts.py`, Biblioteca |

## Complemento da rodada 1 — revisão agrupada e autonomia

| Item | Estado |
| --- | --- |
| Três modos (manual / lote / delegado) | **Não feito** |
| Aprovação de conjunto com versões exatas | **Não feito** (aprovações uma a uma) |
| Delegação registrada por projeto, revogável | **Parcial**: só a instância com `ALTERLIFE_REVIEWER` (ator certo); sem registro de delegação |
| Ator agente × usuário | **Parcial**: nome certo; `actor_kind` ainda "human" na interface |

## Rodada 2 — entendimento do vídeo e Biblioteca assistida

| Item | Estado no código |
| --- | --- |
| Ação de leitura narrativa pelo MCP ou pacote | **Parcial**: ferramentas MCP de leitura e `propose_storyboard_patch` (título, visual, inferência, dúvidas, frames validados) |
| Contexto do vídeo (sinopse, premissa, conflito…) | **Não existe** no Estúdio |
| Por bloco: personagens, cenário, objetos, ação, estados, falas, função, evidências | **Parcial**: só texto livre no bloco; sem estrutura |
| Emoção, intenção, comportamento e mudança por personagem; atmosfera × público | **Não existe** |
| Separar observado / dito / inferido / proposto | **Parcial**: observado × inferência × dúvidas no bloco |
| Propor Biblioteca em lote, sem duplicar | **Parcial**: `propose_library_item` (um por vez, não duplica) |
| Reimportação sem duplicata; evidência alheia recusada | **Feito** para bloco e Biblioteca pelo MCP |
| Cobertura (blocos vistos/não vistos) | **Não existe** |
| Roteiro estruturado alimentando Biblioteca e prompts | **Não existe** |

## Entregas pequenas da rodada 2 (ordem)

1. **2.1 — Leitura narrativa — entregue.**
   - Contexto da história e leitura estruturada por bloco, com evidência e base (observado/dito/inferido/proposto).
   - Vem do Claude pelo MCP (`propose_narrative_reading`) ou por arquivo JSON importado na interface.
   - Página **História**: cobertura, leitura por bloco e aceite agrupado (tudo ou blocos escolhidos), com autoria
     do agente separada da decisão do usuário.
   - Ensaio real: o Claude lê blocos da novela pelo MCP.
2. **2.2 — Da leitura para a Biblioteca — entregue** (títulos do storyboard ficam para a 2.4). A partir da leitura aceita, "criar rascunhos" em lote
   (personagens, aparências, cenários, objetos, vínculos às cenas) e títulos/descrições dos blocos, sem duplicar e
   sem aprovar.
3. **2.3 — Pacote de leitura para o Claude sem MCP — entregue** (02/10/2026). Zip com instruções, falas, blocos, frames,
   Biblioteca relevante e leituras existentes; foto das versões no estúdio; a resposta JSON (com `package_id` e
   `skipped_blocks`) volta pela importação da 2.1, recusada se for de outro projeto ou citar algo fora do pacote, e
   marcada quando baseada em versão antiga.
   - **Corrigido junto:** quem aprovou e o tipo de ator na Biblioteca e em Prompts; duração confirmada (8 s) separada
     da máxima (não conhecida).
   - **Testado:** suítes (571 e 150); percurso pela interface na novela (pacote `L-d0db5b`, resposta escrita só com
     o zip, reimportação, recusa).
   - **Pendente:** teste às cegas numa conversa nova do Claude; revisão da leitura `L-d0db5b` pelo usuário.
4. **2.4 — Prompts alimentados pela leitura — entregue** (com revisão em conjunto e tipo de ator). Ação, emoção e locutor por bloco no "Preparar prompt"; em adaptação,
   não copiar a observação do original.
   - **Pendências da 2.4 — corrigidas antes da 2.3** (02/10/2026):
     - **Corrigido:** continuidade por aparência (modelo v2); duração do clipe por perfil, com opções "dividir" ou
       "adaptar o ritmo" e sem corte ou aceleração silenciosos; modo de referência no pacote (completo, parcial,
       só texto) com "Consistência visual NÃO validada"; aparência do cenário por cena; títulos pela leitura com
       prévia; pacote antigo desatualizado por dependência; decisões sem registro de ator → "não registrado".
     - **Testado:** suítes do backend (566) e da interface (148); percurso pela interface na cena 07 da novela;
       fidelidade byte a byte do pacote `68927f`.
     - **Pendente:** imagens "Moça"; divisão da cena 07 (decisão de direção); prompts 04/05 desatualizados; cenas
       com título novo para aprovar. Detalhes no STATUS.
5. **Depois (complemento da rodada 1):** revisão agrupada/delegada com registro de delegação e `actor_kind` de agente.

Fora desta rodada: Colab (investigado à parte, no Antigravity), automação do Flow, Notion, reutilização entre
projetos. Nenhuma geração no Flow.
