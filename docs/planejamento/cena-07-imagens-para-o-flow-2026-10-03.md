# Cena 07 — imagens de referência a gerar no Flow (03/10/2026)

Levantamento feito nos dados reais, só por leitura (instância do agente, 8799). Nada foi gerado, exportado ou
alterado. Projeto: “Novela — adaptação frutas (ensaio)”. Cena 07: “O pai manda a jabuticaba varrer; a lichia pede mais
chá”. O pacote de vídeo `73e425` (B07) está pronto, mas com **referências parciais**.

## O que falta e qual pacote cobre

| Referência que falta na cena 07 | Pacote de imagens que cobre | Situação |
| --- | --- | --- |
| Alba (lichia) — aparência “Moça” | **Nenhum ainda.** Antes, a imagem principal da Alba: **`47c94d` R02** (`AL-47c94d-R02_…`) | 2ª leva: o prompt da “Moça” só fica pronto com a principal aprovada (ela vai junto como apoio de rosto) |
| Mãe (goiaba) — aparência “Vestido rosado” | **Nenhum ainda.** Antes, a imagem principal da Mãe: **`47c94d` R03** (`AL-47c94d-R03_…`) | 2ª leva, pelo mesmo motivo |
| Sala da casa da família | **`47c94d` R04** (`AL-47c94d-R04_…`) | Pronto para gerar. Também está em `c8db81` R02 (ainda válido); gere por um só, de preferência o `47c94d`, que é o que a Esteira aponta |
| penteadeira com espelho dourado | **Nenhum.** O prompt de imagem está pronto, mas não entrou em pacote | Falta montar um pacote de imagens (Biblioteca → “Montar pacote de imagens”) |
| Vassoura e balde | **Nenhum.** O prompt de imagem está pronto, mas não entrou em pacote | Idem; atenção: há também o objeto “vassoura de palha”, que **não** é o da cena 07 |

- A Esteira só lista personagens e cenários como imagens a gerar. Objetos sem imagem vão só pelo texto, e por isso
  penteadeira e vassoura não aparecem lá como pendência.
- **Não use os itens desatualizados:**
  - `f27150` foi substituído pelo `47c94d`;
  - os itens da Luna “Menina” em `c8db81` (R01) e `f27150` (R02) estão marcados “não gere por este item”.
- O `47c94d` não tem exigência de resolução gravada. Qualquer tamanho vertical (9:16) passa na verificação técnica;
  a resolução fica só informativa.

## Ordem sugerida

1. **Agora, pelo `47c94d`** (baixar em Esteira → “Gerar fora e importar o resultado”, ou na Biblioteca): gere R02
   (Alba), R03 (Mãe) e R04 (Sala). Use o texto e os anexos do pacote, sem reescrever. O R01 (Luna “Menina”) é da
   cena 06.
2. **Objetos:** montar um pacote de imagens com “penteadeira com espelho dourado” e “Vassoura e balde”.
   - Isso não gera nada; posso montar se você autorizar, ou você monta na Biblioteca.
   - Se quiser exigir resolução, preencha largura e altura no formulário. O formulário foi conferido na cópia de
     ensaio nesta rodada.
3. **Importar** os arquivos com o prefixo do item (ex.: `AL-47c94d-R02_tentativa1.png`), na tela da cena 07 ou na
   Esteira, e revisar ali.
   - Aprovar com revisão concluída exige todos os critérios.
   - Uso provisório exige nota.
4. **2ª leva:** com as principais de Alba e Mãe aprovadas, a Esteira vai pedir a decisão por aparência (“Moça”,
   “Vestido rosado”).
   - Escolha **“preparar a imagem certa”** para gerar a imagem própria da aparência.
   - Depois exporte o pacote de imagens que a Esteira propõe; ele leva a principal como apoio de rosto.
5. Com as imagens aprovadas, a Esteira atualiza o prompt da 07 e exporta um pacote de vídeo novo (o `73e425` fica
   substituído).

## Observações

- Luna “Moça” está decidida como **apoio de identidade** (a imagem principal vai só para rosto, cores e
  acabamento).
  - Há um item próprio da “Moça” ainda válido em `c8db81` (R03).
  - Gerar por ele é opcional. Se for usar, mude a decisão para “preparar” na tela da cena.
- A qualidade visual não é validada pelo estúdio. A revisão audiovisual é sua (ou do agente, com os critérios).
