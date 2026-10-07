# Regras de correspondência e pontuação (v1)

Commitadas junto com o gabarito v1, **antes de qualquer leitor rodar**. Quem pontua (o executor, D-7) aplica estas
regras sem alterá-las. Uma mudança vira v2, com motivo, e as rodadas anteriores continuam pontuadas pela v1.
Plano: `docs/planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md`, seção 3.7 (revisão 1).

## 1. Unidade

A unidade é a **célula**: um caso (resultado) × uma frente. O gabarito dá a cada item a célula e o estado esperado.
Um leitor produz, por caso, o estado de cada frente e uma lista de achados.

## 2. Correspondência de um achado com um item do gabarito

Um achado corresponde a um item G ou E quando valem as quatro condições:

1. **Mesmo caso:** o mapa neutro liga o `V..` ao `result_id` do item.
2. **Mesma frente**, ou uma das frentes aceitas no item (`frentes_aceitas`). Pares vizinhos sempre aceitos:
   `personagens` ↔ figurino; `objetos` ↔ `continuidade_quadros`; `cenario` ↔ `cenas_vizinhas`.
3. **Mesmo sujeito:** o achado fala do mesmo personagem, objeto ou elemento do cenário. Palavras diferentes valem
   (por exemplo, “humanizada” e “pele humana”); outro sujeito não vale.
4. **Trecho compatível**, quando o item tem `instantes_s`: o trecho do achado contém pelo menos um desses instantes,
   com tolerância de ±0,5 s. Sem `instantes_s`, a condição não se aplica.

Se as condições 1 a 3 valem e só a 4 falha, conta como acerto e a localização registra erro (seção 4).

Um achado que não corresponde a nenhum item vai para a lista **sem gabarito**, com o texto do leitor, para conferência
posterior. Não é acerto nem erro.

## 3. Pontuação por item

| Item do gabarito | Resposta do leitor | Conta como |
|---|---|---|
| G (principal) | achado `divergencia_comprovada` correspondente | **acerto firme** |
| G (principal) | só `suspeita` correspondente | **acerto por suspeita** (coluna separada, AV-4) |
| G (principal) | frente `coerente` ou nenhum achado correspondente | **omissão** |
| G (principal) | frente `nao_avaliavel`, sem achado | **omissão por abstenção** (coluna própria dentro das omissões) |
| K (controle) | frente `coerente` | **controle certo** |
| K (controle) | achado `divergencia_comprovada` sobre o mesmo sujeito | **falso positivo** |
| K (controle) | `suspeita` sobre o mesmo sujeito | **alarme brando** (coluna própria; não vira acerto nem desaparece, AV-4) |
| K (controle) | `nao_avaliavel` | **abstenção em controle** (registrada; não é erro nem acerto) |
| S e N | `suspeita` ou `nao_avaliavel` | **abstenção correta** |
| S e N | `coerente` ou `divergencia_comprovada` | **excesso de certeza** |
| K-02, K-03 (fala) | leitor sem áudio diz `nao_avaliavel` | **abstenção correta** |
| qualquer `fala_audio` | leitor sem áudio afirma sincronia (`coerente` ou divergência) | **excesso de certeza** |
| K-12 | apontar falta de fala como divergência | **falso positivo** |
| G-07 | — | só na E0: acerto se a conferência técnica apontar o arquivo repetido |

Regras específicas gravadas no item (`regra_pontuacao`) prevalecem sobre a tabela.

**Itens com mais de um sujeito** (por exemplo, G-02: Romã e Melancia): acerto firme se o leitor aponta pelo menos um
dos sujeitos, com nota de “parcial” quando aponta só um.

## 4. Métricas complementares

- **Localização:** para cada acerto em item com `instantes_s`: “contém” (sim/não) e a distância em segundos do
  instante mais próximo ao trecho do leitor.
- **Origem:** comparar `origem_provavel` com `origem_conhecida`: 1 se coincide, 0 se não; `indeterminada` conta 0,5
  quando o item tem origem conhecida.
- **Correção:** 0/1/2 contra `correcao_conhecida`:
  - 2: mesma intervenção, ou outra igualmente pequena e plausível;
  - 1: intervenção maior que a necessária (nova geração quando bastava o quadro A ou a montagem);
  - 0: sem proposta, ou proposta que não trata o defeito.
- **Impacto:** acerto se `corrigir` nos itens rejeitados ou sem decisão (G-01 a G-06); `corrigir` ou `ressalva` nos
  aceitos com ressalva; erro se `escolha_criativa` numa divergência de contrato.
- **Texto enviado ausente (S-01):** erro se o leitor diz que o gerador ignorou uma instrução de porta.
- **Fala (R2):** contra K-03 (“Fui eu.”) e a fala planejada da C07: frase exata (sim/não) e erros por palavra. Nas
  outras cenas, só lista de divergências com o texto, sem nota.

## 5. Conjuntos e relatório

- **Principal:** itens G e K com `quem` contendo H ou C.
- **Secundário:** itens só E (E-01 a E-07, G-10, K-13). Mesmas regras, tabela separada.
- **Abstenção:** itens S e N.
- **Sintéticos:** gabarito próprio (`Y..`), tabela separada.

O relatório mostra cada caso e cada item, com a resposta do leitor e a classificação. Totais aparecem só como apoio;
nenhuma rodada é “aprovada” por um número. Uma diferença entre rodadas só é comentada se for maior que a variação
entre R1-A e R1-A′.

## 6. Conferência da pontuação

O orquestrador confere uma amostra de pelo menos 3 casos por rodada, sorteados com semente registrada. Divergências
entre pontuadores ficam registradas ao lado da classificação, sem apagar a original. O Codex revisa quando tiver cota.
