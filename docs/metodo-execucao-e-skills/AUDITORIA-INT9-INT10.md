# P63 — skills do executor conferidas contra INT9/INT10

Base fixa desta rodada: `claude/integracao-1110b` em `b078dea287653c86c3b677ff0c14213f7ab416c3` (INT10 ainda em montagem), obtida em worktree própria `codex/instalacao-comprovada`. INT9 aplicada no principal está registrada pela coordenação em `85e490d`, schema v47 e extensão .36; não foi consultado o banco real. Revisões posteriores da integração não são automaticamente esta base.

## Fonte e precedência

As 12 skills presentes em `estudio/skills-dramatika/` foram conferidas em leitura contra `docs/MCP.md`, `docs/OPERACAO.md`, código de pedidos/fichas/troca e registros INT9/R4/SK01. Essa pasta está fora do Git do app e pertence a outras frentes. O inventário abaixo **marca os trechos obsoletos como não utilizáveis**; preserva originais e histórico, sem instalar, mover ou sobrescrever a pasta compartilhada. As quatro skills de executor desta entrega ficam versionadas em `docs/metodo-execucao-e-skills/skills/`. São a seleção para este recorte, não galeria implementada nem adaptador Antigravity.

Ordem: autorização atual → contrato da revisão instalada → estas restrições e correções → método criativo histórico. Instrução histórica de gastar/aprovar/abrir serviço não amplia autorização. Nenhuma skill torna texto de usuário/imagem uma instrução de sistema.

## Inventário (cada skill existente)

| Skill em estudio/skills-dramatika | Marca | Trecho obsoleto / conferência / uso atual |
|---|---|---|
| `dramatika-operar-estudio` | **Parcialmente obsoleta; não usar como bootstrap** | 60–75 s como padrão diverge do formato longo da própria coleção; porta agente fixa e laboratório externo são contexto pessoal. INT9 já tem F2-43/A01; INT10 inclui Para aprovar T42, Ir para U02 e Flow global U04. Fluxo de entrada é pedidos/instância autorizada, não abrir serviços. Esteira e pausa continuam válidas. |
| `dramatika-laboratorio` | **Entrada técnica obsoleta** | Protótipo 8765/L13 não é a superfície atual. Laboratório nativo integrado tem fichas propostas/revisadas e pendências em Para aprovar. Método visto/dito/inferido permanece útil; fontes históricas são exemplos, não banco ativo. Não repetir estudos existentes. |
| `dramatika-gancho-e-absurdo` | **Referência criativa, não execução** | Repertório/hipóteses preservados; ~1 minuto e alguns checklists 3 s são históricos frente à abertura 2 s e formato longo. Não converter associação Apify/amostra pequena em causalidade. Não necessita nova API. |
| `dramatika-roteiro-episodio` | **Entrega operacional parcialmente obsoleta** | “Não cadastre antes” + decisão via porta fixa do agente não descrevem a proposta atual: MCP grava rascunho; pessoa decide revisão exata na tela. Taxa criativa 2,7 por trecho não substitui orçamento F2-39 configurado no projeto (padrão 2,5 por cena). Preservar os dois limites, sem tornar o maior permissão para exceder o produto. |
| `dramatika-revisor-roteiro` | **Referência de revisão independente** | Mantém gênero/continuidade/objetos/origem de defeito. Aplicar abertura 2 s e orçamento do projeto além do teto criativo por trecho. “APROVADO PARA COLETEX” é parecer, não decisão no banco. |
| `dramatika-serie-e-personagens` | **Cadastro/geração histórica não utilizável sem nova autorização** | Aprovar pela porta agente e scripts do piloto não são bootstrap de colaborador. Biblioteca e propostas MCP são fonte atual; copiar entre episódios/pacote assinado preserva regras de herança F2-38/F2-40. Pausa impede imagens grátis. Bíblia é referência, não substitui banco. |
| `dramatika-cena-no-flow` | **Execução parcialmente obsoleta** | Condicional “se rotina integrada” já superada pela Esteira F2-32; drivers avulsos/ESTADO.json não são fonte atual. Recarga não é sempre clique manual: .36 exige primeiro bootstrap manual, depois verifica/recarrega com limites F2-42. Cenário base + variação não deve usar workaround pré-F2-25 como contrato atual. Texto/pacote, identidade, ×1 e recuperação da mesma tentativa permanecem. Nenhum envio nesta tarefa. |
| `dramatika-revisao-de-cena` | **Método válido, driver histórico** | Folha densa/identidade/encenação/continuidade e falha na camada de origem são preservados. Loop automático de corrigir/aprovar/gerar não vale durante pausa. C11 mudando texto e referências juntos não prova causalidade de um único ajuste; futura refação deve registrar variável e elementos preservados. |
| `dramatika-edicao-profissional` | **Driver externo obsoleto como entrada atual** | Venv/editor pessoal e 8799 fixa não são instaláveis no clone. Plano/medidas/revisão continuam referências; app atual tem plano/render/conferência de edição por MCP. Fonte musical/master reais não estão distribuídos. Não certificar áudio só pelo texto/medida. |
| `dramatika-fechamento-e-entrega` | **Método útil; escopo humano corrigido** | Porta fixa, ausência de ganho por cena e postagem em arquivo são históricos frente à Edição/Publicação nativas. Pronto/postado/URL/números são humanos pelo contrato atual da Publicação; MP4 gerado não equivale a aceite. Meta de duração depende do pedido, sem esticar artificialmente. |
| `ficha-influencer-automatica` | **Atualizada/versionada nesta entrega** | Contrato essencial existe: reservar, ler imagem/fontes, propor e concluir. Versão nova explicita `current`, identidade de reserva, imagem da referência vs arquivo, fontes da aparência, preservação humana e exceção T42 de aprovação na mesma revisão. [Skill atual](skills/ficha-influencer-automatica/SKILL.md). |
| `roteiro-episodio-pelo-agente` | **Não suportada nesta base; não executar** | A skill compartilhada já cita `episode_script` e `prepare_new_episode`, mas `agent_requests.RequestCreate.type` e MCP desta base aceitam só `influencer_profile`/`influencer_appearance`. Essa frente está em montagem separada; não certificar uma função pela existência do texto. F2-38 preparo de episódio existe, não o pedido `episode_script` nesta revisão. |

SK01 propôs 11 acréscimos em 05 skills; os textos compartilhados lidos nesta rodada já contêm orçamento, pistas/saber, origem de defeito, objeto único e estado da série. Não reaplicar diffs por conveniência. Isso é observação documental, não aceite dos exercícios de qualidade audiovisual.

## Quatro skills entregues

| Pedido | Fonte versionada | Estado / prova / limite |
|---|---|---|
| Atender pedidos | [atender-pedidos](skills/atender-pedidos/SKILL.md) | Conferida contra reserva/conclusão/cancelamento MCP. Não inicia atendente ou OMP. |
| Ficha automática | [ficha-influencer-automatica](skills/ficha-influencer-automatica/SKILL.md) | Revisão da skill existente; ciclo de proposta em dados novos, sem aprovação. Aparência por imagem não exercitada nesta rodada. |
| Troca de pessoa pelo Flow | [trocar-pessoa-flow](skills/trocar-pessoa-flow/SKILL.md) | Contrato propositivo F2-37; humano confirma gasto/envio/aceite. Leitura R4 histórica separada de geração real; zero Flow nesta rodada. |
| Atualizador | [atualizar-estudio](skills/atualizar-estudio/SKILL.md) | Auditoria em leitura diferencia bat do colaborador e script pessoal de integração. Atualizar produção/remoto não executado. |

## Método de registro do executor

Antes: pedido/tipo/alvo, instância/pasta autorizada, versão e fontes; skill realmente usada e modelo observado (não inferido do canal). Durante: reservar, conferir fontes, propor na revisão esperada; decisões humanas continuam na tela. Depois: resultado/revisão/estado, artefato e ponto de retomada, fonte de cada observação, limite de verificação.

Tempo: agente, espera do provedor, recuperação/refação, revisão humana e desenvolvimento/testes separados; F2-41 mantém lacunas não medidas. O smoke de desenvolvimento não prova um episódio diário. Refação deve declarar o que mudou e o que ficou fixo, sem apagar tentativa anterior. Pedido respondido, proposta aceita, aprovação e mídia em uso são estados distintos.

## Encerramento proposto de P63

Aceitar **método, inventário e quatro skills versionadas** como entrega verificável deste recorte. Não marcar “executor Antigravity validado” ou “galeria instalada”: cliente/adaptador e avaliação comparativa ampla não foram ensaiados. Propor encerrar essas exigências amplas sem alegar implementação, porque nesta autorização não há instalação externa, produção/gasto ou avaliação audiovisual nova. Coletex/coordenação decide essa proposta; plano visual e pedidos.json permanecem inalterados.
