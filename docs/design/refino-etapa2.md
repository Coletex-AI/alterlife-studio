# Direção do refino da etapa 2 — Biblioteca, Prompts e limites dos blocos

Registrada em 01/10/2026, antes de codificar, a partir do retorno do usuário sobre `a7beead` (documento
"Refino de apresentação da etapa 2"). Mantém o sistema visual de [`direcao-visual.md`](direcao-visual.md)
(tokens, fontes, temas, ícones e componentes) e as regras de domínio: revisões exatas, aprovação humana,
desatualização, histórico. Não muda o banco nem o pacote; não inicia a etapa 3.

## 1. Páginas do mesmo projeto

| Endereço | Página |
| --- | --- |
| `#/projeto/<id>` (e `?bloco=<id>`) | **Estúdio**: vídeo, linha do tempo, Storyboard, Transcrição, Histórico |
| `#/projeto/<id>/biblioteca` | **Biblioteca**: cartões, filtros, começar |
| `#/projeto/<id>/biblioteca/<item>?passo=…` e `…/biblioteca/novo?tipo=…` | percurso de um item |
| `#/projeto/<id>/prompts` e `…/prompts/<bloco>` | **Prompts**, com a cena escolhida |

- Cabeçalho comum: *Projetos › nome do projeto › página*, nome sempre visível e a navegação **Estúdio ·
  Biblioteca · Prompts** (links, com os contadores de pendências). Cada página continua um único aplicativo
  e usa a mesma API; nada é replicado no backend.
- A cena escolhida passa entre Estúdio e Prompts pelo endereço (`?bloco=` / `/prompts/<bloco>`).
- Links antigos (`#/projeto/<id>`) continuam abrindo o Estúdio. As abas Biblioteca e Prompts saem do Estúdio.
- Alteração não salva: a mesma proteção de hoje (diálogo "Sair sem salvar?" e aviso ao fechar a aba) vale
  para as três páginas.

## 2. Biblioteca

- Abre em **cartões** (imagem, nome, tipo, estado, **próximo passo**), com filtros Todos · Personagens ·
  Cenários · Objetos. Avisos de pendência e desatualização continuam visíveis nos cartões.
- Dois caminhos explícitos: **Criar meu personagem** (e "Novo cenário", "Novo objeto") e, só no projeto do
  piloto (reconhecido pelo vídeo de origem, nunca pelo nome), **Usar o exemplo do piloto** — fechado até ser
  escolhido; nada é acrescentado sem clique.
- **Entenda este exemplo** (piloto): frames da referência a 40 s e 52 s, servidos pela rota de assets
  (`/api/assets/<id>/content`), rotulados como frames do vídeo original — não imagens geradas nem aprovadas.
  Texto: são duas aparências da mesma personagem *naquela história*; na adaptação dá para manter, criar
  outras ou usar só uma. Frame ausente → estado explícito.
- **Percurso de um item** em cinco passos, sobre os dados que já existem (o percurso não cria dado novo nem
  aprova nada ao avançar):
  1. **Quem é** — nome, tipo e "quem é e o que não pode mudar" (identidade), com exemplo no campo vazio, sem
     preencher sozinho. Item existente: edita a mesma revisão seguinte, sem recriar.
  2. **Como aparece** — aparência principal (estilo) e a pergunta "tem outra aparência em alguma cena?". Uma
     aparência basta; outra roupa, forma ou fase vira **variante** do mesmo item. Pode pular. Cenários e
     objetos usam a mesma ideia sem falar em transformação.
  3. **Imagens de referência** — miniatura grande, legenda e "vale para" legível (o item todo ou uma
     aparência). Sem imagem: "Ainda sem imagem de referência" e o botão de carregar.
  4. **Onde aparece** — cenas com miniatura, título e intervalo, e a aparência usada em cada uma. Projeto sem
     cenas: explica que o vínculo vem depois; nada fictício.
  5. **Conferir** — resumo visual (quem é, aparências com miniatura e cenas, imagens), o que falta revisar,
     as aprovações existentes e o caminho para os prompts. Histórico e remoção ficam recolhidos.

## 3. Prompts

- Sequência no topo: **Escolher cena → Conferir personagens e referências → Preparar texto → Revisar**.
- Cena com miniatura, título e tempo; lista do que entra no prompt (elenco, aparência, imagens, estados), com
  link direto para resolver cada pendência na Biblioteca (ou aprovar a cena no Estúdio).
- **Preparar prompt** (texto montado pelo modelo determinístico; não gera imagem nem vídeo). Primeiro o texto
  legível e o estado; os campos ficam em seções com nomes claros, abertas quando falta algo. Versões usadas e
  histórico recolhidos.
- **Aprimorar com um agente** (pacote, importar proposta, comparar campo a campo) fica numa seção à parte;
  proposta pendente continua avisada no topo. Nenhum botão de geração ou de Flow.

## 4. Limites dos blocos (Estúdio)

- Botão **Ajustar início e fim** no bloco abre uma área dedicada (o vídeo continua ao lado): bloco anterior,
  atual e seguinte; para cada limite interno, frames perto dele, falas perto dele e controles — ir ao limite,
  passos de ±1 s, ±0,1 s e ±1 quadro aproximado, ouvir em volta, **Usar este instante**, tempo preciso
  (milésimos) e campo manual. Primeiro início e último fim continuam travados.
- Três coisas separadas e rotuladas: **Limite do bloco**, **Tempo da fala**, **Frame de referência**. Nada muda
  junto sem ação. Antes de salvar: o que o vizinho ganha/perde e o que fica desatualizado (aprovações dos
  blocos e prompts aprovados das duas cenas). Abrir o painel não altera nada.
- Fala listrada: "Pelos tempos registrados, esta fala passa do limite de X s em Y s" e acesso à revisão da
  fala (uma fala só, um segmento só no SRT). Tempo automático continua dito como automático.
- Transição gradual: aviso de imagens misturadas perto do limite; o frame de referência pode ficar mais para
  dentro do bloco sem mover o limite.
- **Tocar bloco**: fim exclusivo; ao terminar, o vídeo volta ao último quadro do bloco e a leitura diz "Fim da
  prévia do bloco N" em vez de mostrar o bloco seguinte; o tempo editorial não muda. Quando o navegador
  oferece `requestVideoFrameCallback`, o painel mostra o tempo do quadro exibido.

## 5. Verificação

Testes do percurso e da conservação de dados (IDs, revisões, aprovações, desatualização), não só da
estrutura; E2E nas páginas novas e no ajuste de limites; axe sobre a tela estável sem relaxar contraste;
capturas reais dos estados pedidos (biblioteca vazia, exemplo do piloto, aparência única, duas aparências com
imagens, cenas, prompt com pendências e pronto) em 1366×768 e 1280×720.
