# Painel local de acompanhamento do OMP

Coletex pediu uma ferramenta visual para acompanhar a tarefa atual e qualquer sessão do OMP. Implementação delegada ao Gemini em sessão independente, fora do produto: `entrega-claude/frentes/gemini-omp/painel-omp/`.

## Desenho e limites

- Interface local em português, refresh de 5 segundos, lista pesquisável/filtros e detalhe por sessão. Modelo/esforço, tarefa, fonte da informação, última atividade, ferramentas/falhas quando disponíveis e estado de entrega/revisão.
- Metadados ao vivo das frentes coordenadas; outras sessões a partir de JSONL oficiais do OMP e raízes adicionais cadastradas. Sessão sem batimento mostra última atividade registrada, não execução presumida.
- Diferenciar ativo confirmado, sem atualização, interrompido e entregue aguardando revisão. Não inferir aceito/integrado pelo final do agente. Sem porcentagem inventada.
- Leitura restrita a metadados permitidos: sem transcript bruto, pensamento interno, argumentos de ferramentas, autenticação ou conteúdo completo de mensagens. Texto não confiável como texto, leitura de caminhos restrita, servidor em loopback, sem controle dos agentes.
- Node instalado, backend nativo e UI local, launcher/manual; testes com fixtures e navegador headless em contexto próprio, 1440/390. Sem instalação global, serviços/portas do estúdio, publicação ou alterações de sessões OMP.

Tarefa: `entrega-claude/frentes/gemini-omp/painel-omp/PA1-PAINEL-VISUAL-SESSOES-OMP.md`. Sessão observada `01a1133a-eb23-7426-b37b-805138cc9786`, modelo `google-antigravity/gemini-3.8-flash` / High verificados. Envio e execução de ferramentas confirmados; painel ainda não entregue/revisado neste registro.

A pesquisa L02 tem sessão separada, arquivos preservados; terminou ao fim desta preparação e aguarda revisão. Não foi interrompida para construir o painel.

## Acompanhamento autorizado

Coletex pediu acompanhamento. Automação heartbeat criada nesta conversa: `acompanhar-geminiomp-laborat-rio-e-painel`, ACTIVE, a cada 10 minutos. Silenciosa sem mudança acionável; revisa e avisa entrega/conclusão, falha relevante ou decisão necessária. Distingue L02, PA1 e retornos anteriores. Após notificar ambas as revisões, pausa; impedimento que dependa de Coletex também pausa. Não integra produto, reinicia serviços, opera Flow, gasta créditos ou envia tarefa nova automaticamente.

Após aprovação técnica do painel, o acompanhamento pode iniciar somente seu servidor próprio em loopback e abrir a URL para Coletex. Isso não autoriza serviço ou modificação no Dramatika. Nenhuma skill instalada globalmente; critérios da skill dashboard-architecture usados no briefing.
