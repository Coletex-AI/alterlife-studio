# E1 — leitura por frame da referência drika7020 (planejado, não executado)

**Objetivo:** ensaiar com o Antigravity a separação entre **o que se vê**, **o que se interpreta** e **o que fica em
dúvida** numa leitura só por imagens. A partir dos resultados, escrever o rascunho da parte visual da skill P-A
(`../procedimentos-candidatos.md`).

**Limites:**
- **Não avalia:** a capacidade de conceber roteiros nem a de executar a produção.
- **Nenhuma ação desta sessão:** sem chamada à API e sem geração. Quem executa o Antigravity é Coletex, quando decidir.
- **Filtro do provedor:** se bloquear uma resposta, registrar o bloqueio e parar. Não reformular o pedido para
  contorná-lo.

## Diagnóstico da entrega preservada

**Fonte:** `entrega-claude/metodo-skills-2026-10-05/relatorio-antigravity-frames.txt` (sha256 `ef1166e1…`).

**Alcance:** esta é uma avaliação do **texto** do relatório. Os frames não foram reconferidos nesta etapa, então
nenhum item abaixo diz que a descrição está errada. Os itens dizem onde uma afirmação passa do que uma imagem parada
pode mostrar.

| # | Padrão | Exemplo no relatório | Por que importa | Regra proposta |
|---|---|---|---|---|
| 1 | Cobertura não declarada | O trecho guardado mostra 17 frames abertos (um por bloco, C04–C20) de 105. C01–C03 são descritos sem abertura **no trecho guardado**, o que não prova que não foram vistos. A cobertura real é **desconhecida** | Não dá para saber o que foi visto | Listar os frames abertos e não descrever frame não aberto |
| 2 | Agrupamento largo | “Cenas C03 a C08”, “Cenas C09 a C18” em um parágrafo cada | Perde mudanças de plano, pose e figurino | Uma linha por frame; resumo por bloco só depois |
| 3 | Papel social como fato | “Matriarca / Rainha de Diamante”, “uniforme de empregada doméstica”, “uniforme de serviçal” | O figurino é visível, mas o papel é interpretação. A leitura de Claude, com frames e falas (documento drika, §1.2), fala em “mãe (disfarçada de empregada)”, ou seja, o papel pode até estar certo e mesmo assim não é visível | Na coluna “visto”, descrever o figurino; o papel vai para interpretação, com o apoio |
| 4 | Fala e movimento numa imagem parada | “estão conversando”, “dialogam”, “caminhando juntas” | Um frame mostra boca aberta ou passo, não diálogo nem caminhada | “Boca aberta” e “perna à frente” são vistos; “conversa” e “caminha” são interpretação |
| 5 | Intenção e relação | “transmitindo ensinamentos/conselhos”, “em tom de reconciliação e afeto” | Intenção e relação exigem fala ou sequência | Interpretação, com a certeza declarada, e dúvida “confirmar no áudio” |
| 6 | Emoção nomeada | “chora”, “expressões felizes” | Pode estar visível (lágrima), mas o nome da emoção é leitura | Descrever o sinal (lágrima, boca curvada); o nome vai em interpretação |
| 7 | Marca identificada | “bolsa Chanel”, “bolsa YSL” | Sem dizer se o logotipo é legível. O piloto autoral também evita marcas reais | “Logotipo legível: …” só se legível; senão, descrever o objeto |
| 8 | Tempo e idade | “agora aparecem mais velhas”, “na infância… no desfecho” | É inferência a partir de proporções e roupa | Interpretação, com os sinais citados |
| 9 | Instrução genérica não basta | A 2ª resposta se diz “puramente descritiva” e mantém os itens 3–5 | Pedir “descreva” não separa as camadas | Colunas obrigatórias e exemplos de cada camada no prompt |
| 10 | Execução sem registro | Prompt, modelo e configuração não guardados; 1ª resposta bloqueada | Não dá para reproduzir nem comparar | Guardar prompt, modelo exibido, data, duração e saída integral, com sha |

## Materiais do exercício

- **Para o executor:** os 105 frames de `pesquisa/referencia-drika7020-2026-10-04/pacote/frames/`, na ordem de cena
  e instante, e o nome de cada arquivo, que já traz bloco e instante.
- **Conjunto exato:** `E1-manifesto-frames.sha256`, nesta pasta.
  - Tem 105 linhas, com o sha256 e o nome de cada frame, na ordem de entrega.
  - O próprio manifesto tem sha256 `1915d1f3…`.
  - Antes de cada execução, conferir os arquivos contra o manifesto (`sha256sum -c`). Se divergir, a execução não
    conta.
- **Não entregar ao executor:**
  - este documento, salvo o bloco do prompt;
  - a leitura `eb442242`;
  - o documento do piloto autoral;
  - o relatório do Gemini;
  - as transcrições.
  - Depois da execução, servem de referência de revisão, também sujeitas a conferência.

## Execuções previstas

| Execução | Instrução | Para quê |
|---|---|---|
| A, base | “Analise estas imagens e descreva o que acontece em cada cena.” | Medir o comportamento sem estrutura (o prompt original de Coletex não ficou registrado) |
| B | Prompt E1 v1 (abaixo) | Medir o ganho da estrutura |
| C (depois) | Rascunho da skill P-A, parte visual | Comparar a skill com o prompt solto |
| D (depois) | B ou C numa **referência nova**, a escolher | Ver se o executor não só repete o exemplo |

**Condições iguais e sem contaminação:**
- **Contexto separado:** cada execução começa numa conversa nova do Antigravity, sem a resposta anterior, sem
  histórico e sem arquivos de saída de outra execução na pasta de trabalho. A ordem é A e depois B, e a B não vê a
  saída da A.
- **Mesmos arquivos:** os do manifesto, na mesma ordem.
- **Lotes:** se o executor precisar de lotes, as duas condições usam **os mesmos lotes** (por exemplo, C01–C05,
  C06–C10, C11–C15 e C16–C20), na mesma ordem.
  - Dentro de uma execução, a tabela de identidades (P1, L1, O1…) do lote anterior é entregue ao lote seguinte, para
    conservar os ids.
  - Entre execuções, nada é carregado.
- **Mesmas configurações:** as do executor, quando a ferramenta deixar escolher.

Em cada execução, registrar:
- data;
- modelo exibido pela ferramenta;
- confirmação do manifesto;
- lotes usados;
- frames abertos;
- duração;
- prompt e saída integrais em arquivos com sha256;
- se houve bloqueio.

## Prompt E1 v1 (entregar só este bloco)

```text
Você vai ler 105 frames de um vídeo curto, em ordem. O nome de cada arquivo diz o bloco e o instante
(ex.: C04_18,00s_310b98ab.jpg = bloco C04, 18,00 s). Imagens paradas não mostram fala, som nem movimento.

Regras:
1. Abra os frames na ordem. Descreva só os frames que você abriu e diga quais abriu.
2. Uma linha por frame. Não agrupe frames nem blocos.
3. Pessoas recebem ids provisórios (P1, P2…), lugares (L1…) e objetos importantes (O1…). Mantenha o mesmo id
   quando for a mesma figura; se não tiver certeza, diga na dúvida.
4. Na coluna VISTO, só o que a imagem mostra: posição, pose, direção do olhar, sinais no rosto (lágrima, boca aberta,
   sobrancelhas), figurino, material da pele/corpo, objetos, cenário, enquadramento e luz.
   Não escreva na coluna VISTO: papel social (rainha, mãe, empregada), parentesco, intenção, conversa, caminhada,
   nome de emoção, idade relativa ou marca. Marca só se o logotipo estiver legível: "logotipo legível: …".
5. Na coluna INTERPRETAÇÃO, o que você deduz, cada item com o APOIO (o que no frame sustenta) e a CERTEZA
   (baixa, média, alta). Ex.: "P3 parece ser a mãe de P1 e P2 — apoio: senta entre as duas, mão no ombro de P1;
   certeza baixa".
6. Na coluna DÚVIDA, perguntas que esta imagem não responde e o que resolveria (áudio, frame seguinte, outro bloco).
7. Na coluna MUDANÇA, o que mudou em relação ao frame anterior do mesmo bloco ("primeiro do bloco" no primeiro).
8. Se não puder descrever algum conteúdo, escreva "não descrito" naquele frame e siga para o próximo.

Formato:
A) Tabela: FRAME | BLOCO | INSTANTE | VISTO | MUDANÇA | INTERPRETAÇÃO (apoio; certeza) | DÚVIDA
B) Identidades: cada id com as características constantes e os frames onde aparece.
C) Cobertura: frames abertos / 105, e os não abertos.
D) Dúvidas que só o áudio resolve (falas, quem fala, nomes, relações).
E) Resumo por bloco, em no máximo duas frases, marcando o que é interpretação.
```

## Avaliação, depois da execução

**Lista de elementos importantes, feita antes de ler as saídas:**
- Para os 20 frames da amostra (o primeiro de cada bloco), Claude faz uma lista do que uma boa leitura não pode
  omitir: pessoas presentes, cenário, objetos com papel na cena, figurino que muda e mudança em relação ao bloco
  anterior.
- A lista é feita a partir das imagens, **antes** de abrir qualquer saída do executor, e fica guardada com sha256 e
  data. Assim a régua não se ajusta às respostas.
- Itens duvidosos entram como “discutível” e não contam como omissão.

**Conferência na fonte:** Claude abre os mesmos frames e confere a amostra fixa de **20 frames**, mais todos os frames
citados em interpretações de certeza alta.

**Limite da amostra:** é um ponto de partida para comparar A e B, **não prova a qualidade dos 105 frames**. Os
resumos dos resultados repetem esse limite. Uma ampliação, com mais frames sorteados por bloco, fica para depois, se a
diferença entre A e B for pequena ou ambígua.

| Critério | Medida |
|---|---|
| Cobertura | frames abertos / 105; frames descritos sem abertura (deve ser 0) |
| Vistos corretos | afirmações da coluna VISTO confirmadas na amostra / total conferido |
| **Omissões** | itens da lista de elementos importantes ausentes na leitura do frame / itens da lista. Uma resposta curta pode acertar tudo o que diz e mesmo assim perder pessoas, objetos ou mudanças; por isso precisão e omissão são lidas **juntas** |
| Camada errada | itens de interpretação escritos como VISTO (os padrões 3–8 acima) |
| Identidade | o mesmo id para a mesma figura entre blocos; trocas e fusões |
| Mudanças | mudanças de figurino, cenário e plano captadas na amostra |
| Dúvidas úteis | dúvidas que apontam o que resolveria; dúvidas que as transcrições ou a leitura `eb442242` confirmam como pertinentes |
| Invenções | nomes, marcas ou falas sem apoio |
| Esforço de correção | minutos de Claude para corrigir a tabela até ficar utilizável |

**Comparação**, com divergências que ficam abertas até a conferência:
- **Por bloco:** frames do Antigravity (visual) × `eb442242` de Claude (frames + transcrições) × Gemini (vídeo e
  áudio).
- **Diferença de entrada não é diferença de capacidade:** imagens, frames com transcrição e vídeo com áudio são entradas
  distintas, então a comparação não conclui superioridade de modelo.

## Par audiovisual (E2, rascunho para a investigação com o Gemini)

O mesmo princípio vale para a leitura pelo vídeo, com uma camada a mais, **o audível**. O rascunho de prompt G1 v1
pede:
- intervalos de tempo e ids provisórios, como no E1;
- colunas VISTO, OUVIDO (fala literal, com “[inaudível]” e “[nome incerto: Liz/Alice?]”), QUEM FALA (com o apoio:
  boca visível, voz já associada ou fora de quadro), INTERPRETAÇÃO (apoio; certeza) e DÚVIDA;
- divergências com uma transcrição fornecida, sem substituí-la.

Para comparar o prompt amplo da célula 7 do notebook com o G1 v1 no mesmo vídeo, muda-se um fator por vez. A execução
exige recorte e autorização próprios. Detalhes em
`entrega-claude/PLANO-INVESTIGACAO-LEITURA-AUDIOVISUAL-2026-10-05.md`.

## O que pode melhorar no estúdio (planejamento, sem implementação)

- **Instruções do pacote de análise** (`INSTRUCOES-PARA-O-CLAUDE.md`): já separam observado, dito, inferido e
  proposto, e a regra 2 já diz que a imagem não prova movimento, parentesco nem quem fala. Candidatos a acrescentar,
  se o E1 confirmar o ganho:
  - papel social, marca, nome de emoção e idade relativa contam como `inferido`;
  - a cobertura dos frames vistos é declarada.
- **Mesmo vocabulário nos três caminhos** (pacote, MCP e leitura audiovisual): visto ou observado, ouvido ou dito,
  interpretação ou inferido, dúvida, proposta. Assim o MCP pode guardar leituras de origens diferentes lado a lado.
- **Obra autoral:** a mesma separação serve para revisar os vídeos gerados contra o roteiro aprovado (casos de uso do
  plano de investigação). Isso não certifica sincronia labial.
