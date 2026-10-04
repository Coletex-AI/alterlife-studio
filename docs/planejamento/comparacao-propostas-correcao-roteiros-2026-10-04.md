# Comparação das 11 propostas de correção dos roteiros (04/10/2026)

> **Situação:** as 11 propostas estão **pendentes** na cópia (8797), em Prompts. Nada foi aplicado nem aprovado.
> Os trechos abaixo foram lidos das propostas gravadas e dos roteiros atuais, sem gravar nada, pelo script
> `pesquisa/roteiro-cena-antigravity/12-comparar-propostas.py`. Saída completa: `comparacao-propostas.json`.

**Conferência automática:**
- cada proposta muda só as linhas indicadas, e quem fala é o mesmo antes e depois, em todas;
- nenhuma proposta mexe nos **locutores incertos**: “Locutor não identificado” nas cenas 03, 06, 07 e 08 e “Guardiã
  das memórias, depois a rainha” na 27 continuam como estão;
- as revisões de base são as atuais (05 e 37 na rev. 4; as outras na rev. 5). Nenhuma proposta está desatualizada.

## Como ler

- **A — Grafia e nomes:** corrige a escrita da transcrição ou maiúsculas de nomes. Não muda o que é dito.
- **B — Corrige a transcrição e muda o sentido literal da fala:** volta ao que a cena quer dizer (a ação da cena e as
  cenas vizinhas confirmam), mas a frase gravada hoje diz outra coisa.
- **C — Termo da adaptação:** troca uma palavra do original pela da adaptação. O sentido na história é o mesmo; muda
  o texto que vai à geração.

Nenhuma proposta muda acontecimentos, personagens ou ordem da história.

**⇄ Acompanha:** a cena vizinha só **cita** a fala (na linha “Sem fala gerada… é gerada na cena X”, que diz para NÃO
gerar a fala ali). Ela deve ser aceita junto da principal, para as duas citarem o mesmo texto.

## Grupos que devem ser decididos juntos

| Principal | Acompanham | Correção |
|---|---|---|
| **18** | 17 e 19 | “viram” → “virão” |
| **28** | 27 | “luna e alba” → “Luna e Alba” |
| **36** | 37 | “Porque ele escolheu a luna.” → “Por que ele escolheu a Luna?” |

**Atenção para as cenas 19 e 36:** a proposta de cada uma traz duas correções no mesmo campo (Falas), e aceitar é
por campo.
- **Cena 19:** a citação de “virão”, que acompanha a 18, e “Luna” com maiúscula.
- **Cena 36:** “abençoem” e “Por que … Luna?”.

Para aceitar só uma das correções, eu refaço a proposta separada.

## Comparação

### Cena 05 — C, termo da adaptação
- **Contexto:** o pai decide os papéis das duas; a mãe lembra que são irmãs. A fala anterior é “Então está decidido.”
  e a seguinte é “E a jabuticaba vai cuidar dela.”
- **Atual:** Pai (caju): “A **roza branca** será criada como uma princesa.” (4,04–6,04 s)
- **Proposto:** Pai (caju): “A **lichia** será criada como uma princesa.”
- **Motivo:** termo do original sem adaptar (“roza” é a grafia da transcrição). O glossário diz “a branca” → “a
  lichia”, e as cenas 03 e 04 já dizem “lichia imperial”.
- **Alternativa:** “A lichia imperial será criada como uma princesa.”

### Cena 16 — C, termo da adaptação (na ação)
- **Contexto:** jardim diante da casa. Na fala da mesma cena, o rei diz: “Lichias imperiais e jabuticabas imperiais
  não podem nascer de frutas comuns.”
- **Atual (O que acontece):** “Isso não é possível”: lichias imperiais e **negras** não podem nascer de frutas comuns.
  A mãe responde: “Porque elas não nasceram de nós”.
- **Proposto:** … lichias imperiais e **jabuticabas imperiais** não podem nascer de frutas comuns. …
- **Motivo:** a ação ainda tem o termo do original (“negras”); ela vai à geração e passa a bater com a fala.

### Cena 18 — B, transcrição que muda o sentido literal (principal do grupo 17, 18 e 19)
- **Contexto:** a ação diz “O rei diz que todos irão com ele”. Logo depois, na 19: “Somente no palácio descobriremos
  quem Luna realmente é.”
- **Atual:** Rei (jabuticaba): “Todos vocês **viram** comigo.” (0,00–1,72 s; a voz começa no fim da 17 e termina no
  começo da 19)
- **Proposto:** “Todos vocês **virão** comigo.”
- **Motivo:** “viram” (verbo *ver*, no passado) é erro da transcrição. O sentido da cena é “virão” (verbo *vir*, no
  futuro).

### Cena 17 — ⇄ acompanha a 18
- **Atual:** Sem fala gerada no fim desta cena (1,40 s): “Todos vocês **viram** comigo.” é gerada na cena 18…
- **Proposto:** … “Todos vocês **virão** comigo.” …
- **Motivo:** só a citação. A fala continua sendo gerada só na 18.

### Cena 19 — ⇄ acompanha a 18 + A, nome
- **Atual:**
  - Sem fala gerada no começo desta cena (0,02 s): “Todos vocês **viram** comigo.” é gerada na cena 18…
  - Rei (jabuticaba): “Somente no palácio descobriremos quem **luna** realmente é.” (0,02–6,70 s)
- **Proposto:**
  - … “Todos vocês **virão** comigo.” …
  - … quem **Luna** realmente é.
- **Motivo:** a citação acompanha a 18, e o nome próprio leva maiúscula. A ação da cena já escreve “Luna”.

### Cena 22 — B, acrescenta palavras
- **Contexto:** a ação diz “A rainha fala de uma antiga história sobre um casal de reinos opostos”. A fala continua
  na 23: “que se apaixonou quando esse amor ainda era proibido.”
- **Atual:** Rainha (lichia), tia do rei: “**Tiga** história sobre um casal de reinos opostos” (0,00–4,00 s)
- **Proposto:** “**Existe uma antiga** história sobre um casal de reinos opostos”
- **Motivo:** o começo da frase foi cortado na transcrição. A mesma expressão aparece na 27: “Guardiã, existe uma
  antiga história.”
- **Cuidado:** a frase fica mais longa nos mesmos 4 s.
- **Alternativa mínima, que só conserta a palavra:** “Antiga história sobre um casal de reinos opostos”.

### Cena 24 — A, grafia
- **Contexto:** a ação já diz “Precisamos procurar a guardiã das memórias.” A fala segue na 25: “Ela poderá confirmar
  se essa história pertence aos pais de vocês.”
- **Atual:** Rainha (lichia), tia do rei: “Precisamos procurar **aguardiandas** memórias.”
- **Proposto:** “Precisamos procurar **a guardiã das** memórias.”
- **Motivo:** erro da transcrição; o texto passa a bater com a ação da cena.

### Cena 28 — A, nomes (principal do grupo 27 e 28)
- **Atual:** Rainha (lichia), tia do rei: “Precisamos descobrir se **luna e alba** são filhas desse casal.”
- **Proposto:** … se **Luna e Alba** são filhas desse casal.
- **Motivo:** nomes próprios em minúscula.

### Cena 27 — ⇄ acompanha a 28
- **Atual:** Sem fala gerada no fim desta cena (1,45 s): “Precisamos descobrir se **luna e alba** são filhas desse
  casal.” é gerada na cena 28…
- **Proposto:** … se **Luna e Alba** …
- **Motivo:** só a citação. A atribuição incerta “Guardiã das memórias, depois a rainha”, na linha anterior, não muda.

### Cena 36 — A, grafia + B, pergunta (principal do grupo 36 e 37)
- **Contexto:** a fala anterior é Mãe (goiaba): “Tudo pronto para o casamento.” A ação da 37 diz: Alba: “Por que ele
  escolheu a Luna? Ela é uma jabuticaba e eu sou uma lichia.”
- **Atual:**
  - Rainha (lichia), tia do rei: “Que as flores **abençou em** essa união.”
  - Alba (lichia): “**Porque** ele escolheu a **luna.**”
- **Proposto:**
  - “Que as flores **abençoem** essa união.”
  - “**Por que** ele escolheu a **Luna?**”
- **Motivo:**
  - “abençou em” é erro da transcrição (A);
  - a fala de Alba é uma pergunta, como diz a ação da 37 (B). Hoje ela está gravada como afirmação.

### Cena 37 — ⇄ acompanha a 36
- **Atual:** Sem fala gerada no começo desta cena (1,69 s): “**Porque** ele escolheu a **luna.**” é gerada na cena 36…
- **Proposto:** … “**Por que** ele escolheu a **Luna?**” …
- **Motivo:** só a citação.

## O que acontece se você aceitar

- **Revisão nova:** aceitar uma proposta cria uma revisão do roteiro em **rascunho**, que ainda precisa da sua
  aprovação. Descartar não muda nada.
- **Quadro A:** as 11 cenas têm um pacote do Quadro A montado (`ca7e5a` para 05, 16, 17, 18, 19 e 22; `f2a4e1` para
  24, 27, 28, 36 e 37). Com a revisão nova aprovada, esse pacote fica desatualizado: o estúdio pede para montar de
  novo, mesmo que a mudança seja só na fala. Montar não gasta créditos.
  - Na 05 há uma tentativa do Quadro A esperando revisão; ela continua lá.
- **Sinopse:** cada roteiro que mudar faz a sinopse aparecer como “precisa de revisão”. Ela pode ser revista uma vez
  só, depois de você decidir as propostas.
- **Esteira:** enquanto as propostas estiverem pendentes, essas 11 cenas aparecem lá com “proposta pendente”.
