# Proposta: abertura do Roteiro e leitura consolidada (04/10/2026)

> **Situação:** proposta, **não implementada**. Aguarda Coletex. A organização da Área da Cena fica como está.
> O exemplo abaixo foi montado só por leitura, a partir da cópia de 04/10 (8797), com o script
> `pesquisa/roteiro-cena-antigravity/08-exemplo-abertura-e-leitura.py`. A saída completa está em
> `exemplo-abertura-e-leitura.md`. Nada foi gravado: roteiros, aprovações e contexto ficam intactos.

## 1. Pedido

A área Roteiro precisa de duas coisas:
- logo no início, uma visão clara e resumida do que trata a história;
- a possibilidade de consultar o roteiro consolidado em sequência.

As duas devem vir do roteiro adaptado real, com as fontes à vista e as lacunas ditas. Nada pode ser inventado.

## 2. Fontes que existem hoje

| Fonte | O que tem | Procedência |
|---|---|---|
| Contexto da história aceito | Premissa, sinopse, conflito, estrutura, personagens, eventos e incertezas | Leitura do **original**, com os nomes do original (rosas). Foi copiada do projeto “Novela — ensaio técnico” e aceita pelo **agente** em 03/10. |
| Adaptação | 11 papéis do elenco (original → item da Biblioteca) e o glossário | Elenco aprovado por Coletex em 04/10 e registrado pelo agente. |
| Roteiros de produção das 41 cenas | Onde, o que acontece, começo e fim, atuação, objetos e falas com tempo | Texto adaptado que vai à geração: 40 aprovados e 1 desatualizado (cena 08). |
| Esteira | A situação de cada cena | Estado real. |
| Cenários ligados às cenas | O cenário da Biblioteca de cada cena | Adaptação. |

## 3. Lacunas encontradas (dados reais)

- **G1 — Não existe uma sinopse da adaptação.** A única sinopse é a da leitura do original, com os nomes do original.
  Além disso, o contexto foi aceito pelo agente, não por Coletex.
- **G2 — A troca automática pelo glossário não serve como sinopse.** É a mesma troca usada nos prompts. Aplicada à
  sinopse, ela deixa resíduos:
  - “duas bebês-rosa — uma branca e uma negra”;
  - “lichia imperial”.

  Por isso não proponho mostrá-la.
- **G3 — A estrutura do original não diz em que cenas cada parte acontece.** São 5 partes (abandono → criação
  desigual → rei e revelação → origem pela guardiã → casamento e ciúme). Não existe ligação gravada entre parte e cena.
- **G4 — As cenas 11 a 41 vêm só das falas.** Segundo a própria leitura, só as cenas 01 a 08 foram vistas em
  quadros; o resto vem da transcrição. Por isso vários “O que acontece” são só uma fala citada. Exemplos:
  - 35: “Então nada impede que você seja minha rainha.”;
  - 36: “Tudo pronto para o casamento.”…
- **G5 — Falas:**
  - as cenas 01, 02, 30 e 31 não têm fala;
  - as cenas 03, 06, 07 e 08 têm falas com “Locutor não identificado”.
- **G6 — O roteiro da cena 08 está desatualizado.** Ele aparece com esse selo, e o texto é o atual.

## 4. Proposta

### 4.1 Abertura, antes da tabela: card “Do que trata a história”

No mesmo estilo dos cards do Antigravity:

1. **Premissa**, numa frase, com o selo “leitura do original”.
2. **Sinopse do original**, com os nomes do original e o mesmo selo. Ao lado, o **elenco da adaptação** como
   tabela de correspondência: original → adaptação, com o nome e a imagem da Biblioteca. A sinopse não é reescrita.
3. **A história em sequências:** as cenas seguidas que têm o mesmo cenário ligado formam uma sequência. Cada
   sequência mostra as cenas, a duração e o “O que acontece” da primeira cena, como está no roteiro. São 12
   sequências. O agrupamento é automático, pelo cenário, e é dito assim.
4. **Números:** 41 cenas, 259,1 s planejados, roteiros (40 aprovados, 1 desatualizado) e produção (3 vídeos
   validados, 3 pacotes prontos, 34 aguardam o Quadro A, 1 desatualizado).
5. **Incertezas e lacunas:** as três incertezas da leitura e as lacunas G1–G6, cada uma com o link para onde se
   resolve (História, Prompts, cena).

### 4.2 Leitura consolidada

A área ganha dois modos de ver: **Tabela** (como hoje) e **Roteiro em sequência**.

- **Uma página de leitura contínua**, com um título por sequência e, em cada cena:
  - um cabeçalho com o número, o título de produção e o selo do roteiro (revisão e estado), a duração e o cenário;
  - o “O que acontece”;
  - as falas, em forma de roteiro.
- **Botão “mostrar todos os campos”.** Ele acrescenta Onde, Começa e Termina, Atuação e Objetos, exatamente como
  estão no roteiro de produção.
- **Índice** das sequências e das cenas, e “Abrir área” em cada cena.
- **Só leitura.** Para editar, o caminho continua sendo Prompts ou a Área da Cena.

## 5. Decisões de Coletex

- **D1 — Sinopse da adaptação (G1):**
  - (a) mostrar só a do original identificada, com o elenco ao lado. **Recomendado agora**;
  - (b) depois, o agente propõe uma sinopse adaptada a partir dos 41 roteiros aprovados. Ela seria um texto novo e
    precisaria de um lugar próprio, com aprovação e histórico. Isso amplia o escopo.
- **D2 — Partes da história (G3):**
  - agrupar as cenas por cenário, automático e dito assim. **Recomendado**;
  - ou Coletex liga as 5 partes da estrutura às cenas. Isso é uma decisão de direção que precisa ser gravada.
- **D3 — Leitura consolidada:** padrão compacto (o que acontece e falas) com a opção de mostrar todos os campos.
  **Recomendado.** A outra possibilidade é mostrar sempre todos os campos.

## 6. Exemplo real (trecho)

Ver o fim deste documento e `pesquisa/roteiro-cena-antigravity/exemplo-abertura-e-leitura.md`.
