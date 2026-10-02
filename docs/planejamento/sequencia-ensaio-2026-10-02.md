# Sequência do ensaio curto e do segundo piloto — 02/10/2026

Registro feito por Claude a pedido de Coletex. Complementa
[`ensaio-mcp-dois-blocos-pt-br-2026-10-02.md`](ensaio-mcp-dois-blocos-pt-br-2026-10-02.md) e
[`leitura-narrativa-e-biblioteca-2026-10-02.md`](leitura-narrativa-e-biblioteca-2026-10-02.md).

## Ordem combinada

1. **Piloto, bloco 01**: Coletex revisa e aprova na página Prompts (tela simplificada), monta o pacote de vídeo, gera
   no Flow à mão, devolve o MP4; Claude importa e monta a prévia do trecho com **áudio só da adaptação**.
2. **Segundo piloto do zero** — `exemplo-novela.mp4`, projeto separado (“Novela — ensaio técnico”), preservando o
   piloto original. Da importação pela interface até o **pacote pronto para o Flow** (feito em 02/10/2026, blocos
   04 e 05). Claude pode revisar e aprovar 1–2 blocos **só neste projeto**, pela interface, como ensaio técnico (não é
   o aceite artístico de Coletex). Sem editar o banco, sem aprovação automática no MCP, sem gerar no Flow.
3. Coletex gera no Flow; depois: importação, prévia com áudio da adaptação e conferência.
4. Só então: sinopse/trama do vídeo inteiro, análise por bloco em lote, roteiro adaptado/enriquecido.
5. **Depois da primeira entrega real**: reutilização de assets entre histórias e exportação para o Notion.

## Regra das imagens no Flow

**Corrigido em 02/10/2026 (tarde), após as gerações reais:** o limite de 3 era da **imagem**; em **vídeo** Coletex
anexou 4 no Omni (`omni com 4 referencias.mp4`). O limite agora vale **por operação/modelo**
(`backend/src/alterlife/domain/flow_capabilities.py`): imagem 3; vídeo Omni 4 confirmadas; Veo Fast/Lite 3 confirmadas;
máximo do vídeo ainda não conhecido. Nada é cortado em silêncio: o que passa do limite fica listado no pacote como “fora
desta operação”, e acima do confirmado vem um aviso. A escolha automática leva até 4: primeiro os itens **essenciais**
da cena, depois uma por personagem, cenário e objeto. Só as escolhidas precisam estar aprovadas e entram no pacote.

## Leitura narrativa e Biblioteca: o que existe e o que falta (02/10/2026)

| Item | Situação |
| --- | --- |
| Importar vídeo/link, transcrever, frames e blocos automáticos | existe (etapa 3) |
| Blocos com quem/onde/o que acontece/falas | **pelo agente via MCP** (`propose_storyboard_patch`, com frames da sessão como evidência); a análise automática cria blocos sem descrição e com a primeira fala como título |
| Personagens, cenários e objetos em rascunho com evidência visual | **novo: `propose_library_item`** (MCP) — rascunho, aparência separada da identidade, recortes de frames com origem; sem aprovação |
| Falas da adaptação pt-BR separadas da transcrição | existe (campo “Falas (pt-BR)” do prompt) |
| Até 3 imagens por geração, com função e troca | **novo** (prompt + pacote + fila) |
| Sinopse/trama global, roteiro enriquecido | falta (próximo incremento, depois do ciclo curto) |
| Pacote de análise para o Claude da assinatura (sem MCP) | falta |
| Reutilização entre histórias, Notion | depois da primeira entrega real |

## Depois das gerações reais (revisão de 02/10/2026, tarde)

Ordem de saída pedida por Coletex, com a situação:

1. Registrar os resultados e corrigir a exportação, os essenciais e a rastreabilidade — **feito** (STATUS, incremento 5).
2. Preparar um bloco de adaptação com assets novos, em projeto de ensaio separado, e apresentar as referências
   próprias e os textos efetivamente exportados — **feito**: `entrega-ensaio\adaptacao-jabuticaba-bloco01\`, pacote `024a32`.
3. Coletex gera à mão — **aguardando**.
4. Importar e conferir; Coletex aprova artisticamente; prévia com áudio da adaptação.
5. Só então ampliar a integração (blocos 04–05 da novela, Notion, reutilização de assets).

Regra nova: **o texto enviado ao Flow é sempre o do pacote exportado pelo estúdio** (`prompts/AL-…txt`), da revisão
aprovada. Não existe arquivo de texto paralelo resumido.
