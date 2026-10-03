# Retorno da geração externa: exportar → executar fora → importar → revisar → seguir a Esteira (03/10/2026)

Pedido do usuário (03/10/2026): completar esse percurso **pela interface**, com transferência manual dos arquivos
produzidos pelo Antigravity, sem conectar o Colab nem criar arquitetura, fila ou painel novos. Este documento registra
a proposta aprovada (com os ajustes do usuário) e a entrega.

## 1. O que já existia

| Etapa | Imagens (Biblioteca/Esteira) | Vídeos (Produção) |
| --- | --- | --- |
| Exportar | Pacote de imagens com prompt, apoio, revisão da ficha e direção de arte; item desatualizado e pacote substituído (rodada 3.2) | Pacote de vídeo com o texto aprovado byte a byte, referências com função, modelo previsto, duração e cenas fora |
| Ligar | Prefixo `AL-<código>-Rnn` obrigatório; sem prefixo, recusava | Prefixo `AL-<código>-Bnn`; sem prefixo, “sem item” e ligação à mão depois |
| Tentativa / modelo | Tentativa pelo nome; modelo informado só pela Biblioteca | Nada além do modelo previsto no pacote |
| Áudio | — | Só “tem áudio” e o fim da fala; na montagem, mudo por padrão |
| Verificação técnica | Formato e dimensões | ffprobe (ok, inválido ou não conferido), duração e fim da fala |
| Aprovação | Rascunho; Biblioteca ou conjunto da Esteira | Um botão; bloqueia item desatualizado |

## 2. Lacunas reais (antes desta entrega)

1. Recibo da execução real: faltavam tentativa e modelo do vídeo, origem do áudio e referências realmente usadas.
2. Imagem sem prefixo era recusada, sem ligação manual.
3. Imagem de item desatualizado podia ser aprovada.
4. Recebido, verificação técnica e revisão audiovisual não apareciam separados; a imagem não conferia a proporção
   pedida; a aprovação era um clique sem critérios.
5. A decisão sobre vídeo não registrava o tipo do ator (usuário ou agente).
6. Áudio: as falas agora são geradas, mas a montagem deixava o áudio gerado mudo por padrão, sem saber a origem.
7. Importação dividida: a Esteira só importava imagens.

## 3. Proposta aprovada, com os ajustes do usuário

- **Recibo** separado do pedido:
  - o que o pacote pediu (modelo, referências) aparece só como sugestão;
  - o recibo traz tentativa, executor, modelo/workflow efetivo, referências usadas, origem e tratamento do áudio e o
    vínculo à revisão;
  - desconhecido é aceito explicitamente;
  - o JSON opcional é validado e nunca aprova.
- **Três estados** por resultado, com a verificação técnica contra o que a tarefa pediu:
  - nada de 720 × 1280 ou dez segundos universais;
  - exigência obrigatória × recomendação, com o motivo de cada bloqueio.
- **Revisão audiovisual** por usuário ou agente (nome e tipo):
  - o agente pode revisar e aprovar no projeto delegado, e a aprovação aparece como do agente;
  - critério não avaliado fica pendente; ressalva exige nota.
- **Imagens:** ligação manual sem prefixo, bloqueio de item desatualizado e histórico de tentativas sem sobrescrever.
- **Esteira:** importa imagens, vídeos e recibos.
- **Montagem:** resultado novo preserva o áudio aprovado (nativo ou TTS com lip-sync), no lugar do original, com
  política visível e alterável.
  - Não sobrepõe o original automaticamente e não altera montagens existentes.
  - Origem desconhecida aparece como desconhecida.
  - Origem e tratamento do áudio ficam registrados separadamente.

## 4. Entrega

### Dados (migração 0025, `0025_retorno_externo.sql`)

- `generation_results`:
  - `receipt_json` (recibo);
  - `review_json` (critérios);
  - `decided_kind` (human/agent);
  - `audio_default` (`preserve` em resultado novo; NULL nos anteriores = mudo, como antes).
- `asset_results`: uma linha por tentativa de imagem.
  - Liga o pacote, o item, a imagem da Biblioteca e o arquivo, pelo prefixo ou à mão.
  - Guarda tentativa, dimensões, recibo e critérios.
  - As imagens geradas importadas antes viram tentativas (pelo pacote e item gravados na origem do arquivo).
- `timeline_audio_choices.policy` aceita `preserve`.

### Regras (`backend/src/alterlife/production/returns.py`)

- **Verificação técnica:**
  - **Obrigatórias** (bloqueiam a aprovação, com o motivo):
    - arquivo legível;
    - ligado a um item que ainda vale;
    - orientação oposta à pedida (horizontal × vertical).
  - **Recomendadas** (viram ressalva):
    - proporção diferente da pedida em mais de 2 %, ou quadrada para 9:16;
    - duração menor que a planejada daquele bloco;
    - cena com falas e arquivo sem áudio;
    - fala que passa do bloco.
  - **Informativa:** a resolução medida; a tarefa não pede resolução.
  - A proporção pedida vem do pacote: a do projeto no vídeo, a do texto do prompt de imagem na imagem.
- **Critérios da revisão:**
  - **Vídeo:** identidade e aparências, ação e atuação, fala pt-BR e sincronia labial (só se a cena tem falas),
    continuidade.
  - **Imagem:** identidade e aparência, enquadramento, acabamento, sem texto.
- **Recibo em JSON (`alterlife.recibo-execucao/1`):** conferido contra projeto, pacote, item, revisão (prompt; ou
  ficha e aparência) e SHA-256 de um arquivo já importado para aquele item. Campos que tentam decidir (`approved`,
  `status`, `decision`…) são recusados.

### Interface

- **Componente comum** `ResultStages` (Produção e Esteira), em três partes:
  - **Recebido:**
    - arquivo e ligação;
    - “pedido pelo pacote (sugestão, não confirma o uso)”;
    - recibo ou “não informado”;
    - lista do que ficou desconhecido;
    - formulário em que o previsto só entra se a pessoa clicar.
  - **Verificação técnica:** cada checagem com o nível e o motivo.
  - **Revisão audiovisual:** quem decidiu (agente ou usuário), critérios e pendências.
- **Esteira:**
  - **Importar:** “Importar resultados (imagens, vídeos, recibos .json)”, encaminhando pelo prefixo; sem prefixo, a
    pessoa escolhe o item e importa ligado a ele.
  - **Tentativas de imagem:** aparecem sob o item do pacote, com recibo e revisão.
  - **Imagem que não aprova:** a cena para com o motivo (“rejeite esta tentativa… e importe outra”), sem virar
    pergunta de uso da imagem principal.
  - **Produção da cena:** mostra quem aprovou o vídeo e os critérios pendentes.
- **Produção:**
  - o cartão do vídeo ganha os três estados;
  - “Aprovar” fica desabilitado com o motivo quando a verificação técnica bloqueia;
  - a decisão envia os critérios marcados.
- **Montagem:**
  - política por bloco: preservar (no lugar do original), mudo, ou somar ao original (dupla voz);
  - mostra o motivo (padrão de resultado novo, de resultado anterior ou escolha de alguém) e a origem e o tratamento
    do recibo;
  - tem “Voltar ao padrão”;
  - prévia em modo original: no bloco “preservar”, o original fica mudo naquele trecho;
  - pacote CapCut com a instrução nova.

### Validação

- **Testes automatizados:**
  - backend: 4 testes novos em `test_retorno_externo.py` e testes de montagem atualizados;
  - interface: 5 testes novos em `retorno-externo.test.tsx`;
  - números das suítes no STATUS.
- **Pela interface, na cópia de ensaio** (`pesquisa\retorno-externo\copia-dados`, 8797, agente):
  - arquivos **sintéticos** em `pesquisa\retorno-externo\sinteticos\`;
  - evidências em `02-percurso.cjs/.log`, `03-imagem-que-nao-aprova.cjs/.log` e `capturas\`;
  - os dados reais não foram tocados pelo ensaio (614 eventos no histórico antes e depois).
- **Não validado:** qualidade audiovisual, identidade, atuação, fala e sincronia de qualquer resultado real. Os
  arquivos sintéticos só exercitam a importação e os bloqueios. Isso fica para quando o Antigravity entregar os
  resultados.

## 5. Ajustes depois da entrega (03/10/2026)

Pedido do usuário depois de `cb68add`:

1. **Uso provisório × revisão concluída.**
   - O agente pode autorizar **uso provisório com nota**, separado da **revisão concluída**.
   - “Aprovar” exige todos os critérios avaliados; com algum pendente, é recusado com a lista.
   - Uso provisório entra no uso (montagem; a imagem libera a Esteira), mas aparece como provisório. A Esteira só
     mostra “vídeo validado” com a revisão concluída.
   - Aprovações anteriores sem critérios contam como provisórias.
   - Quem decidiu (nome e tipo) fica registrado.
2. **Exigências da tarefa** (`TaskRequirements`: largura e altura exatas; duração máxima no vídeo).
   - **Onde se gravam:** no pacote de vídeo (formulário da Produção, lote da Esteira, API) e no de imagens (lote da
     Esteira, API).
   - **No pacote:** vão no manifesto e no `prompts.txt`.
   - **Na verificação:** fora delas, o resultado é não conforme (obrigatório), mesmo montável com faixas.
   - **Sem exigência gravada,** nada é exigido: nenhum valor universal e nada inventado para pacotes antigos.

Validação pela interface numa cópia de ensaio, com arquivos sintéticos: `pesquisa\retorno-externo-r33\`
(`02-percurso.cjs/.log`, capturas). A qualidade audiovisual continua não validada.

## 6. Situação no fim de 03/10/2026

- **Implementado e validado só com arquivos sintéticos:** o retorno externo (`cb68add` e `695a7b3`), numa cópia de
  ensaio.
- **Validação audiovisual real: pendente.** Nenhum resultado real foi importado, revisado ou montado.
- **Antigravity: atuação encerrada pelo usuário.** O resultado audiovisual não atendeu ao pedido. Os arquivos dele não
  são importados como entrega aprovada, e o experimento não é retomado.
- **Nesta etapa, nenhuma geração nova e nenhuma integração com o Colab.** O agente não assume o Colab.
- **Próxima etapa:** simplificação do Estúdio (tela por cena), em `tela-da-cena-2026-10-03.md`.
