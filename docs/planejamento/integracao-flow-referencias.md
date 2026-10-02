# Imagens automáticas no Flow com a ELTON FLOW 1.5.3 adaptada (complemento da etapa 5)

Pedido do usuário (02/10/2026), guardado como foi entregue em
[`integracao-flow-referencias-pedido.md`](integracao-flow-referencias-pedido.md). Este documento registra o plano, o
que foi implementado, o que foi testado (só com extensão e Flow **simulados**) e o que falta validar no Flow real.

> **Situação:** implementado e testado na nuvem com o Flow simulado. **Integração real não validada**: nenhum envio
> ao Flow real foi feito daqui e nenhum crédito foi gasto. O primeiro aceite real é do usuário, com UMA cena.

## 1. Plano

Circuito pedido: escolher cenas com prompt aprovado → conferir as referências de cada cena → iniciar a fila → a
extensão anexa as referências certas e envia o texto no Flow → os resultados voltam ligados à cena e à revisão do
prompt → o usuário revisa e aprova no estúdio. Só imagens; uma pessoa e uma fila sequencial por vez.

Divisão de responsabilidades:

| Quem | Faz | Não faz |
| --- | --- | --- |
| **Estúdio** | Decide o que pode ir (prompt aprovado na revisão atual, referências aprovadas com arquivo presente), cria a exportação de imagens da etapa 5, guarda cada tentativa e o seu estado, confere de novo antes de cada envio, decide se uma mídia pertence à tentativa, importa pelos serviços da etapa 5 | Abrir o Flow, falar com o Google, guardar cookie ou senha, aprovar sozinho |
| **Extensão AlterLife Flow** (cópia adaptada) | Pede a próxima tarefa, anexa as referências e confirma, avisa o estúdio antes de clicar em Criar, lista as mídias do projeto do Flow, baixa e entrega ao estúdio as que ele atribuir | Escolher o que enviar, reenviar sozinha, decidir a quem pertence uma mídia |

## 2. Implementação

### Código original e adaptação

- `extensao/original/ELTON-FLOW-v1.5.3/`: cópia intacta (bytes exatos; SHA-256 em
  `extensao/original/ELTON-FLOW-v1.5.3.sha256`; `.gitattributes` com `-text`). Não é a pasta "v2" (1.3.4).
- `extensao/alterlife-flow/`: versão adaptada, **1.5.3-alterlife.1**, com crédito ao autor (Elton Machado) no
  manifesto, no painel e no código. Instalação e atualização: [`extensao/LEIA-ME.md`](../../extensao/LEIA-ME.md) e
  `scripts/extensao-flow.ps1`.

Achados da inspeção estática e o que a adaptação fez:

| Achado no original | Na adaptada |
| --- | --- |
| `sidepanel.js:77` — TXT vira um prompt por linha | Sem importação de TXT. O estúdio manda **um item por vez**, com o texto aprovado inteiro (multilinha); cabeçalhos e nomes de cena não viram pedidos |
| `sidepanel.js:793` — `refImage: null` | Cada tarefa traz as referências aprovadas do item (identidade, variante, papel, hash); a extensão busca os bytes no estúdio e confere o hash antes de anexar |
| `content.js:608` — uma referência só | `AL_PREPARE` anexa N imagens, uma a uma, confirmando a contagem a cada uma |
| `content.js:275` — anexo não confirmado só avisava | Sem confirmação, não envia: a tentativa vira erro "antes do envio" (nada gasto) e a fila pausa. O estúdio confere a lista (índice e hash) anexada |
| Anexos da cena anterior | Removidos antes de anexar (botão de remover de cada miniatura); se sobrar algum, não envia |
| `sidepanel.js:524` — nome do arquivo tirado do prompt | Nome dado pelo estúdio: `AL-<código>-B<nn>_tentativa<n>[_k].<ext>`. O texto enviado ao Flow não leva prefixo nem metadados |
| `sidepanel.js:579` — "primeira mídia nova" | A extensão só relata as mídias do projeto; o estúdio atribui quando é **nova** (fora da lista de antes do envio), **do mesmo texto** (espaços normalizados), **criada depois do envio** (tolerância de 2 min para diferença de relógio entre o computador e o Flow) e de **um único pedido** (`workflowId`). Senão vira "escolha o item" ou "incerto" |
| `sidepanel.js:847` — concluído sem download | "Concluído" só quando **todas** as mídias atribuídas chegaram e foram importadas; faltou uma → erro "recuperação incompleta" |
| `service-worker.js:255` — download pela aba logada | Reaproveitado (`fetchMediaAsDataUrl` no MAIN world da aba do Flow), mas a imagem vai direto ao estúdio, não para Downloads; sem documento offscreen |
| Manifesto sem a origem local | `host_permissions` acrescenta só `http://127.0.0.1/*` e `http://localhost/*`; o painel recusa endereço que não seja deste computador |

### Vínculo local (requisito 6)

- O estúdio gera um **código de uso único** (8 caracteres, 10 minutos); a extensão o troca por um **token**. O estúdio
  guarda só o hash do token e a **origem** `chrome-extension://<id>` que se vinculou.
- As rotas da extensão ficam em `/api/ponte/` e exigem as duas coisas: origem de extensão **e** token daquela origem.
  Todas são POST (o navegador sempre manda Origin). Página qualquer (inclusive o Flow) recebe 403; extensão sem token
  recebe 401; extensão vinculada não entra no resto da API (403).
- O token só abre: sinal de vida, próxima tarefa, bytes das referências **da tentativa em andamento** (e só antes do
  envio), eventos da tentativa, lista de mídias vistas, entrega de arquivo e conclusão. Não há caminho livre nem
  comando. As proteções de Host e Origin do resto da API ficaram como estavam.
- Desvincular no estúdio revoga o token.

### Fila (requisitos 2, 7, 8, 10, 11 e 12)

- Banco versão **9** (`0009_fila_flow.sql`): vínculos, códigos, filas, itens e tentativas, e as mídias do Flow
  atribuídas a cada tentativa. IDs explícitos de projeto, exportação, item, bloco, prompt e revisão, e tentativa.
- Criar a fila confere tudo e cria uma **exportação de imagens da etapa 5** com as cenas escolhidas; a fila nasce
  **pronta, sem enviar**. **Iniciar** exige a confirmação de gasto. Uma fila aberta por vez; até 20 cenas; 1 a 5
  tentativas por cena.
- Estados da tentativa: aguardando upload das referências → anexando → referências conferidas → **enviando** (a
  partir daqui pode ter gasto) → enviado → gerando → recuperando → importando → concluído (a revisar); ou o Flow
  recusou, incerto, escolha o item, erro (com a etapa) e descartado antes de enviar.
- Antes de cada envio o item é conferido de novo: prompt na mesma revisão e aprovado, texto igual ao exportado,
  referências iguais às da exportação (revisão e hash). Mudou → item **bloqueado**, sem adaptar o pedido; a fila
  segue para o próximo.
- **Nada é reenviado sozinho**: o que passou de "enviando" volta à extensão só como **verificar**. Tempo esgotado sem
  resultado → **incerto**, a fila pausa e a pessoa escolhe: *Procurar de novo (não gasta)* ou *Nova tentativa (gasta
  créditos)*. Tentativas anteriores ficam guardadas.
- Qualquer problema (anexo não confirmado, recusa do Flow, erro, incerto, escolha pendente) **pausa** a fila.
- Resultados entram como **a revisar** pelos serviços de importação da etapa 5 (hash, validação da imagem, revisão).
  Imagem sem associação comprovada entra **sem item** ("escolha o item"). A automação não aprova nada.

### Referências (requisitos 3 e 4)

- Vão as referências **aprovadas** do item (as `reference_versions` da exportação), com nome, variante, papel e hash.
  O **frame do vídeo original nunca vai** como identidade: aparece só como guia de enquadramento.
- Bloqueia o item: personagem sem imagem aprovada, arquivo ausente ou mudado, mais de **3** referências (limite
  provisório até conferir o Flow real; acima disso bloqueia, não corta). Cenário ou objeto sem imagem: aviso.
- A página Produção mostra miniaturas, nomes, variante e papel antes de criar a fila, e o motivo de cada bloqueio
  com como resolver.

### Interface

Página **Produção → Imagens automáticas no Flow (extensão)**: estado da extensão (disponível/indisponível, Flow
aberto), **Vincular extensão**, escolha das cenas, **Conferir referências**, **Criar fila (não envia)**, **Iniciar** com
confirmação de gasto, **Pausar**, **Parar**, estado de cada cena e de cada tentativa e as ações por cena. Painel da
extensão: endereço do estúdio, código, **Conectar à fila do estúdio**, situação do Flow e registro do que fez.

## 3. Testes simulados (executados na nuvem, sem conta nem crédito)

| Onde | O que cobre |
| --- | --- |
| `backend/tests/test_fila_flow.py` (20) | Contrato estúdio ↔ extensão com extensão e Flow **simulados** em memória: vínculo por código e origem; código vencido; conferência com miniaturas, arquivo ausente, várias referências, frame só como enquadramento; personagem sem imagem e limite de referências; fila completa com referências certas, nomes `AL-…_tentativa1_k.png`, IDs e aprovação só humana; anexo não confirmado ou sobrando; só uma referência quando a cena pede duas; prompt mudado antes do envio, durante a fila e depois do envio (resultado desatualizado); mídia concorrente; mesmo texto em dois pedidos vira escolha; classificação pura; download/importação recusados; recuperação incompleta procurada de novo sem reenviar; reinício depois do envio nunca reenvia (estúdio e extensão reiniciados, entrega duplicada sem importar duas vezes); reinício antes do envio recomeça a mesma tentativa; falha do Flow pausa e limite de tentativas; parar descarta o que não foi enviado; uma fila por vez |
| `frontend/tests/fila-flow.test.tsx` (4) e `extensao-util.test.ts` (2) | Interface: vínculo, miniaturas e bloqueio, confirmação de gasto (cancelar não envia), incerto com "procurar de novo"; funções do painel (endereço só local, filtro de mídias, lista estável) |
| `frontend/e2e/fluxo-fila-flow.spec.ts` (1) | **Extensão carregada de verdade no Chromium**, estúdio real e um **Flow simulado** servido pelo Playwright em `labs.google` (nenhuma requisição sai para o Google): vínculo por código (endereço não local recusado), conferência com miniaturas, nada sai antes de Iniciar, confirmação de gasto, **duas cenas consecutivas com referências diferentes** (2 e 1), anexo que sobrou removido, prompt multilinha como um item, 4 imagens de volta como "a revisar" com os nomes certos, nenhuma aprovação, origens não vinculadas recusadas |

O Flow simulado imita só o que a extensão usa (caixa no estilo Slate, colar imagem vira miniatura com botão de
remover, botão Criar com `arrow_forward`, `flow.projectInitialData` e `media.getMediaUrlRedirect`). **Não prova que
o Flow real se comporta assim.**

## 4. Validação real pendente (Windows, pelo usuário)

> **Atualização de 02/10/2026 (vista no Windows, sessão "Subir estúdio no Windows"):** o Flow mudou para
> `flow.google.com/project/<id>`, com a tela em formato de conversa. A extensão passou a reconhecer os dois endereços
> (manifesto, painel, busca da mídia na origem da aba). **Os seletores e a API `/fx/api/trpc/...` não foram
> ajustados às cegas**: isso espera a inspeção sem gerar (passo 2 abaixo, item 13 do STATUS). O Flow simulado dos
> testes continua imitando a tela antiga.

Nada abaixo foi executado. Gasta créditos só quando o usuário decidir.

1. Instalar a extensão (`scripts\extensao-flow.ps1`, [`extensao/LEIA-ME.md`](../../extensao/LEIA-ME.md)); o banco migra
   para a versão 9 com backup; vincular pelo código.
2. **Inspeção sem gerar** (sem clicar em Iniciar): abrir um projeto do Flow, colar à mão 2–3 imagens na caixa do prompt
   e conferir: as miniaturas aparecem dentro da caixa? Cada uma tem botão de remover? Qual o limite de imagens?
   Anotar o que for diferente; os seletores ficam em `extensao/alterlife-flow/selectors.js`.
3. **Primeiro aceite real: UMA cena** com uma imagem de referência. Criar a fila só com ela, *Iniciar*, acompanhar no
   painel e no estúdio. Conferir: a referência certa anexada no Flow; o texto inteiro; a imagem gerada chegou como "a
   revisar" com `AL-…-B<nn>_tentativa1…`; nada foi aprovado. Relatar o que foi enviado, recebido e comprovado.
4. Depois, **duas cenas com referências diferentes** (ex.: blocos 01 e 02 do piloto): conferir que a segunda não levou
   anexos da primeira.
5. Se algo ficar "incerto", usar *Procurar de novo* antes de qualquer nova tentativa.

Riscos que só o Flow real mostra: seletores dos anexos; limite de referências; se o Flow guarda o texto enviado igual
(a associação depende disso); quantas imagens cada pedido gera; nome do botão Criar. Vídeo fica para depois.
