# Lacuna: a Esteira não acompanha a obra autoral (05/10/2026)

**Estado: não implementada.** É a próxima lacuna a resolver **antes de produzir** o piloto autoral. Não é parte da
Fase 2 (montagem e exportação) nem foi autorizada.

## Situação hoje

- `pipeline/service.py` monta a Esteira de cada cena a partir da **leitura narrativa aceita**: título pela leitura,
  elenco da adaptação, plano da Biblioteca pela leitura, propostas de prompt pela leitura. Depois vêm aprovação e
  produção.
- **Na obra autoral não há leitura narrativa.** Desde `441abdd`, a primeira etapa só diz: “Cena do Roteiro autoral
  aprovado. A Esteira ainda não acompanha a obra autoral: siga pela tela da cena e por Prompts.” As etapas seguintes
  ficam em espera.
  - É um **encaminhamento temporário**, não uma Esteira autoral.
- **Consequências:**
  - a coluna “Situação na Esteira” do Roteiro e o “próximo passo” da tela da cena não avançam;
  - a Esteira não prepara pacotes nem filas da obra autoral.
  - O roteiro de produção, a aprovação e os pacotes continuam funcionando pela tela da cena e por Prompts, como
    mostram os testes do ponto 4.
- **Não declarar autonomia completa** só porque existem o roteiro autoral e o MCP.

## Recorte proposto (a detalhar e autorizar)

Uma trilha da Esteira para `origin_kind = "autoral"`, que reaproveita o que já não depende da leitura:

| Etapa | Na obra autoral |
|---|---|
| Origem | “Roteiro autoral aprovado (rev. N)”, com a validade das fontes (AF1); revisão desatualizada pede renovação |
| Título | Vem do roteiro autoral; não há título “da leitura” a aplicar |
| Biblioteca | Itens da cena (personagens, cenário, objetos, com aparência) aprovados, e imagem da aparência ou decisão de apoio; o próximo passo leva à Biblioteca ou à Esteira de imagens, como hoje |
| Prompt | Roteiro de produção existente e em dia; propostas pendentes “pelo roteiro autoral” (campos editados à mão) aparecem para decidir |
| Aprovação | Aprovação do roteiro de produção (própria, D-P2) |
| Produção | Igual à de hoje: quadro A, pacote, fila, resultado. Não depende da leitura |

## Critérios de aceite (para quando for autorizada)

1. Em projeto com vídeo, a Esteira fica **idêntica** à de hoje, o que se confere por comparação com os testes atuais.
2. Na obra autoral, cada cena avança pelas etapas acima, com o próximo passo certo em cada situação:
   - item sem aprovação;
   - aparência sem imagem;
   - roteiro de produção desatualizado ou com proposta pendente;
   - quadro A ausente;
   - pacote desatualizado.
3. Nenhuma etapa inventa conteúdo nem aprova sozinha. Proposta pendente e decisão continuam com a pessoa ou com o
   agente delegado.
4. Ensaio em cópia pela interface e pelo MCP, sem geração e sem Flow: a cena autoral chega até “pacote pronto” por
   pacote simulado.
5. Interface em português, computador e celular, temas claro e escuro.

## Dependências e ordem

- Depois do aceite e da aplicação da Fase 1.
- Antes de gerar qualquer mídia do piloto autoral, o que ainda depende de R-2 (a história) e de autorização de geração.
- A Fase 2 (montagem e exportação) pode ser planejada em paralelo, mas a produção das cenas passa pela Esteira.
