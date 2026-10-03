# Proposta: uma tela por cena (simplificação do Estúdio) — 03/10/2026

Estado: **proposta, não implementada.** Prioridade definida pelo usuário depois do encerramento do Antigravity: nesta
etapa não há geração nova nem integração com o Colab.

## Problema

Para entender e fazer andar uma cena, hoje é preciso passar por quatro páginas:

| Página | Mostra |
| --- | --- |
| História | Leitura aceita, evidências e títulos |
| Biblioteca | Fichas, aparências e imagens |
| Prompts | Texto, revisões, dúvidas e aprovação |
| Esteira | Etapas, próxima ação, decisões por aparência, pacotes e tentativas |

A Produção ainda guarda o vídeo e a montagem. Os dados e as ações já existem: falta reunir o que é de UMA cena num
lugar só.

## Proposta

A página Prompts já tem uma vista por cena (`#/projeto/<id>/prompts/<cena>`): o que acontece, quem aparece, imagens,
falas e um único próximo passo. A proposta é transformá-la na **tela da cena**, ligada a partir da Esteira (“Abrir a
cena”), com cena anterior e próxima. As demais páginas continuam como visão de todas as cenas.

### O que a pessoa (ou o agente) faz nessa tela

| Bloco | Mostra | Ações (todas por mecanismos que já existem) |
| --- | --- | --- |
| Cabeçalho | Título de produção e original, tempos, faixa de etapas da Esteira e **um próximo passo** | Executar a próxima ação **desta cena** (o mesmo `pipeline/run`, só com esta cena); responder ali as escolhas que ela pede |
| Roteiro de produção | O que acontece, onde, ação, emoção, “por que a cena existe” (leitura aceita) e o texto de Ação do prompt; evidências recolhidas | Propor o texto pela leitura (o mesmo da Esteira); para aceitar outra leitura, link para a História |
| Elenco e aparências | Cada personagem, cenário e objeto com a **aparência usada nesta cena**, “Quem é” e a aparência; contradição de ficha apontada; decisão sobre a imagem principal | Rever a decisão (o mesmo `appearance-references`); abrir a ficha no passo certo da Biblioteca |
| Referências | Imagens que vão ao vídeo e a função de cada uma; o que falta; tentativas de imagem desta cena com os três estados | Exportar o pacote de imagens desta cena; importar resultado; informar recibo; revisar (concluída, provisória ou rejeitar) |
| Falas | Falas pt-BR com locutor e tempo; dúvidas da leitura; fala que atravessa o limite da cena | Decidir dúvida e duração (os mesmos `decidir_prompt`); editar o campo Falas |
| Prompt, pacote e vídeo | Texto final (recolhido), estado da aprovação, pacote atual, resultado de vídeo com os três estados e a política de áudio da montagem | Aprovar em conjunto o que falta **desta cena**; exportar; importar o vídeo; revisar; trocar a política de áudio do bloco |

Nada novo é cadastrado ou aprovado em paralelo: cada ação chama o endpoint e a regra que já existem. As aprovações
continuam as mesmas: revisão em conjunto, decisões por aparência e revisão audiovisual.

### Mudanças mínimas

1. **Interface.** A vista por cena do Prompts ganha quatro blocos:
   - roteiro (dados da História);
   - elenco e aparências (Biblioteca e decisões);
   - referências (tentativas e pacote de imagens);
   - vídeo e montagem.

   Reaproveita os componentes que já existem: `SceneSummary`, `NextStepCard`, `ResultStagesPanel`, `ReviewDecision`,
   a escolha da Esteira e o seletor de política de áudio. A Esteira ganha o link “Abrir a cena”.
2. **Leitura dos dados.** Primeiro, compor no navegador os endpoints que já existem (`pipeline`, `narrative`,
   `prompts`, `flow/results`, `asset-results`, `timeline`). Se ficar lento, um só endpoint de leitura
   `GET /api/projects/{id}/scenes/{bloco}` que junta essas mesmas visões, sem tabela nova.
3. **Ação da cena.** O botão de próximo passo chama `pipeline/run` com `block_ids = [esta cena]` e as escolhas
   respondidas na tela. Isso já é suportado.
4. **Nada muda nas regras:** aprovações, versões, pacotes e bloqueios continuam como estão.

### As duas limitações que restam (entram nesta etapa)

1. **Exigências de imagem no formulário da Biblioteca.**
   - **Hoje:** o pacote de imagens grava a resolução exigida pelo lote da Esteira e pela API, mas o formulário “Montar
     pacote de imagens” da Biblioteca não tem os campos.
   - **Mudança:** pôr ali o mesmo `RequirementsFields` (largura e altura; sem duração, porque é imagem), também usado
     no bloco Referências da tela da cena. Sem valor informado, nada é exigido, como hoje.
2. **Aprovação em conjunto com imagens.**
   - **Hoje:** a revisão em conjunto (Prompts e Esteira) aprova imagens sem critérios. Elas passam a contar como uso
     provisório, mas isso só aparece depois, na tentativa.
   - **Mudança:**
     - a lista do conjunto marca cada imagem como “entra em **uso provisório** (revisão audiovisual não feita no
       conjunto)”;
     - com imagem no conjunto, o painel pede **uma nota** (regra do uso provisório) e grava a decisão das tentativas
       como provisória, com quem decidiu;
     - a mensagem final diz quantas imagens ficaram provisórias;
     - na tela da cena, essas imagens têm o selo “uso provisório” e a ação “concluir a revisão”.
   - Nenhuma aprovação nova: é a mesma decisão do conjunto, registrada com o modo certo.

### Fora desta etapa

- Geração nova, Colab e executor externo.
- Planejamento de planos e quadro-chave.
- Entrada por roteiro próprio ou ideia.
- Modos manual, lote e delegado.

### Como verificar (quando for implementada)

- **Percurso:** pela interface, numa cópia de ensaio, nas cenas 06–08 do derivado. Partir da Esteira (“Abrir a
  cena”), entender a cena e chegar ao pacote sem abrir outra página, contando as navegações antes e depois.
- **Regras e bloqueios:**
  - conjunto com imagem pede nota e mostra uso provisório;
  - exigência de imagem pelo formulário da Biblioteca deixa não conforme o arquivo fora dela.
- **Testes automatizados:** dos blocos novos e das duas limitações.
- **Qualidade audiovisual:** continua não validada. Não há mídia real nesta etapa.

## Implementação e validação (03/10/2026)

**Implementada** (commit local, sem push). O resultado e as contagens estão no STATUS, em “Tela da cena (03/10/2026) —
ENTREGUE”. As evidências estão em `pesquisa	ela-da-cena\`.

- **Diferenças em relação à proposta:**
  - sem o `GET /scenes/{bloco}`: a tela junta as visões existentes (8 consultas);
  - a exportação na tela leva, no mesmo pacote, as cenas vizinhas prontas (marcáveis), para não partir o pacote único
    do trecho;
  - o selo de resultado em uso provisório deixou de dizer “aprovado” (também em Produção).
- **Percurso antes × depois** (páginas / cliques / campos / procuras): **8 / 36 / 2 / 10** e **9 / 24 / 2 / 1**.
  - Áreas abertas: 5 → 2.
  - Rever a decisão e levar 06–08 ao pacote custa 13 cliques na tela da cena, contra 6 no lote da Esteira contado de
    forma justa. Para várias cenas, o lote segue mais curto.
- **Conferido pela interface:**
  - cena sem leitura;
  - referências ausentes;
  - versões desatualizadas depois de mudar a decisão;
  - vídeo e imagem em uso provisório;
  - conjunto com imagem gerada: nota obrigatória e uso provisório comunicado;
  - imagem bloqueada pela verificação técnica fora do conjunto.
- **Só por teste automatizado:**
  - exigências de imagem no formulário da Biblioteca;
  - painel de conjunto em Prompts.
- **Não validada:** qualidade audiovisual (só arquivos sintéticos).
