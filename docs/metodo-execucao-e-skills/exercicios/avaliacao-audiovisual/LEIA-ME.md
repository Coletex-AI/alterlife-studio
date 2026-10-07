# Avaliação audiovisual: material do ensaio cego dos leitores

> **Esta pasta contém o gabarito.** Nada dela vai para a área dos pacotes nem para um leitor em teste. Os leitores
> rodam fora de `AlterLife Studio` (plano, seção 3.1). A exceção são os textos de `prompts-leitura/`, que são as
> instruções entregues ao leitor.

Plano: `docs/planejamento/plano-avaliacao-audiovisual-regua-2026-10-06.md` (revisão 1).
Registro: `docs/metodo-execucao-e-skills/projetos/avaliacao-audiovisual-regua-e-ensaio.md`.

| Arquivo | O que é | Vai ao leitor? |
|---|---|---|
| `prompts-leitura/P-DIAG-v1.md` | Diagnóstico de uma cena com a régua | sim |
| `prompts-leitura/P-LIVRE-v1.md` | Controle: mesmo formato, sem a régua | sim |
| `prompts-leitura/P-FALA-v1.md` | Complemento de fala, só se a sonda provar entrada de áudio na R4 | sim, se usado |
| `prompts-leitura/P-VIZ-v1.md` | Emendas da montagem | sim |
| `esquema-leitura-cena-v1.json`, `esquema-leitura-montagem-v1.json` | JSON Schema da saída | não (o formato vai dentro do prompt) |
| `exemplos/exemplo-sintetico-cena-v1.json` | Saída sintética que valida no esquema | não |
| `gabarito-avaliacao-audiovisual-piloto-v1.json` | **Gabarito v1**, congelado antes de qualquer leitor | **nunca** |
| `gabarito-avaliacao-audiovisual-piloto-v2.json` | **Gabarito v2** (07/10): v1 + escuta de Coletex e porta da C08; vigente para pontuar | **nunca** |
| `regras-correspondencia-v1.md` | Como pontuar, commitado com o gabarito | **nunca** |
| `mapa-neutro-v1.json` (passo 3) | Id neutro → resultado | **nunca** |
| `gabarito-sinteticos-v1.json` (passo 3) | Gabarito dos casos `Y..` | **nunca** |

Os SHA-256 de cada arquivo congelado ficam no registro do método e no STATUS.
