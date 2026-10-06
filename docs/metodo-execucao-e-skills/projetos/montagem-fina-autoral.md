# Montagem fina autoral — corte de entrada/saída e ganho por cena — registro do método

**Estado (06/10/2026):** **plano revisado, não implementado.** Revisão 1 (`2a91e98`) conferida pelo Codex:
MF-P1, MF-P2 e MF-P4 encerrados; MF-P3/R-MF-9 aceitos. O complemento MF-P3-C de R-MF-10 está escrito e aguarda a
revisão final.
Nenhum ramo ou worktree de implementação, migração de dados reais, serviço ou render do piloto.

**Fontes:** encaminhamento `entrega-claude/RETOMADA-CLAUDE-TERMINAL-MONTAGEM-FINA-2026-10-06.md`; plano
`docs/planejamento/plano-montagem-fina-autoral-2026-10-06.md`; sequência em
`docs/planejamento/proxima-entrega-pos-piloto-2026-10-06.md`.

## Etapas

06/10/2026 — Codex: revisão final do complemento **628defa**, diff conferido sobre f628840. MF-P3-C aceito; nenhuma pendência documental restante. Parecer `entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-628defa-2026-10-06.md`. Execução Tarefas 0–10 encaminhada em texto para cópia/worktree, seguindo o pedido prévio de Coletex; aplicação ao principal (11) permanece separada. Não repetir a prova anterior de metadados nem suítes do produto para alteração documental. Implementação ainda não validada nesta revisão. O custo da releitura e a proteção do conteúdo realmente entregue continuam verificações da execução.

| # | Etapa | Commit | Observação de método |
|---|---|---|---|
| P | Desenho e plano (documental) | este commit | Código lido antes de desenhar; dados do piloto conferidos só em leitura (`GET` na 8742 e SQLite `mode=ro`). O plano fixa as referências de ouro do piloto (`6b50c577…`/`7efeb751…`) para provar que, sem ajuste, nada muda |
| R | Revisão independente do plano pelo Codex | posterior a 84412ff; somente documentos | Conferiu o plano contra o código; pediu identidade da proposta/consentimentos, caminho independente de restauração, validade ao retornar ao padrão e alcance do ganho medido. Seis intervalos sintéticos com quadros/hashes corretos; SQL em memória; caminho autoral `mute` conferido via `montage_mode`. HTML: 24 conferências, 65 pedidos atuais e 48 históricos preservados |
| P1 | Revisão 1 do plano (MF-P1–MF-P4) | este commit (sobre `3040dc0`) | Só documentos. Antes de escrever a regra de validade, o código foi relido (`export_eligibility`, `output_view`, `TimelineView.final`), e daí saíram R-MF-9 e R-MF-10. Mantidos R-MF-1–R-MF-8 (R-MF-8 só reescrito) e as 12 tarefas; 32 testes nomeados novos (3 renomeados) e 3 passos de ensaio (8a–8c) acrescentados |
| P1-C | Complemento MF-P3-C (R-MF-10) | este commit (sobre `f628840`) | Só documentos. Saiu o cache por (tamanho, `mtime_ns`). Os bytes são relidos ao selecionar como atual (só nas saídas compatíveis) e ao entregar; erro de leitura não libera; a F2-I1 fica igual. 7 testes novos, 1 removido (o do cache) e o passo de ensaio 8d; nos controles do 8c, o MP4 apagado não derruba a marcação e a prévia intactas |

## Ferramentas e skills

- Modelo da sessão: `claude-opus-5-5` (Claude Code, Claude Terminal). Skills invocadas: `superpowers:using-superpowers`
  (início da sessão) e `superpowers:writing-plans` (plugin superpowers 6.1.1). O formato da skill foi adaptado ao dos
  planos do projeto (contratos, tarefas, testes nomeados), com código só nos pontos críticos (migração, modelos,
  quadros e cadeia do FFmpeg).
- Sem subagentes. Suítes de produto não rodadas, porque a alteração é só documental.

## Revisão do Codex — evidências e limites

- [Parecer MF-P1–MF-P4](../../../../entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-84412ff-2026-10-06.md).
- [Evidência das provas locais](../../../../entrega-claude/revisao-montagem-fina-84412ff-2026-10-06/conferencia.json).
- Ferramentas: leitura de código/documentos e histórico Git, Python do ambiente instalado, FFmpeg com fonte sintética
  em memória, SQLite em memória, navegador automatizado apenas sobre o HTML documental local. Skills lidas nesta
  retomada da revisão: `superpowers:using-superpowers` e `superpowers:verification-before-completion` (6.4.1).
- A hipótese inicial de diferença nos quadros pelo arredondamento foi testada e descartada em seis casos. Não
  afirmar que um defeito existe antes da reprodução.
- Uma conferência do helper de áudio isolado sugeriu problema com `mute`; a leitura do chamador mostrou que o
  caminho autoral converte o modo antes do render. A prova foi corrigida para usar esse caminho e passou. Não
  confundir comportamento de helper isolado com o produto completo.
- O SQL foi composto com as migrações existentes e aplicado com sucesso, mas as tabelas anteriores estavam vazias.
  Não chamar isso de prova de preservação de linhas reais. Essa prova continua no ensaio da implementação.
- As quatro correções pedidas são lacunas/contradições do plano, não reproduções de um recurso já implementado.
  As recomendações de ganho neutro e validade ao restaurar precisam ficar explícitas no documento reapresentado.
- Nenhuma escrita em dados reais, decisão de produção, render do piloto, Flow, crédito ou reinício de serviço.
  Nenhuma skill criada, instalada ou validada por esta revisão.

## Lições candidatas a procedimento

- Revisão 1: [parecer](../../../../entrega-claude/REVISAO-PLANO-MONTAGEM-FINA-2a91e98-2026-10-06.md) e
  [prova de cache](../../../../entrega-claude/revisao-montagem-fina-2a91e98-2026-10-06/cache-conferencia.json).
  Metadados podem permanecer iguais após mudança de bytes: uma otimização de cache não é prova nova de integridade.
  Conferências usadas: diff documental, código dos chamadores, SQL em memória, seis intervalos sintéticos e fixture
  de arquivo do mesmo tamanho com data preservada. Nenhuma skill criada ou dados reais escritos.

- Antes de pôr um campo novo num documento de validade versionado, conferir se subir a versão desatualiza saídas já
  aceitas. Aqui, subir `SNAPSHOT_VERSION` marcaria o MP4 aceito do piloto como desatualizado: daí os campos
  condicionais com teste por campo (R-MF-6).
- Somar durações cortadas em µs fracionários deriva imagem e som; a grade de quadros da saída precisa ser a unidade
  guardada.
- (Revisão 1) Uma confirmação de risco precisa ser presa à proposta exata, não só à chave do risco: chaves iguais
  podem descrever cortes diferentes.
- (Revisão 1) A operação de desfazer não pode herdar as pré-condições da operação de fazer: restaurar não depende do
  insumo que pode ter sumido.
- (Revisão 1) Afirmações absolutas (“nunca volta a ser atual”) precisam ser testadas contra o ciclo A → B → A antes de
  entrar num plano.
- (MF-P3-C) Num plano, uma otimização (cache) não pode ser a prova de uma garantia (integridade). Onde a garantia
  decide algo, como “atual” ou a entrega, a prova é refeita; o cache, quando houver, serve só para o que não decide.
