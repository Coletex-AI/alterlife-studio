# Fase 6: Frontend, Dashboard e Diretrizes de Design & Engenharia

**Documento de Referência Arquitetural para a Fase 6**  
**Projeto:** Bot de Trading Multiagente (	bot)  
**Data:** 2026-09-12  

---

## 1. Visão Geral e Princípios de Design

A interface gráfica (Frontend) do 	bot não é um painel genérico de demonstração; é um **Terminal Institucional de Trading e Auditoria de Agentes**. 

### Princípios Inegociáveis:
1. **Anti-Slop Estrito:** Proibição de layouts genéricos de IA, cartões cinzentos repetitivos ou elementos amadores. A estética deve seguir o padrão de ferramentas financeiras de alto nível (estilo *Linear.app*, *Bloomberg Terminal* ou *TradingView Dark Theme*).
2. **Alta Densidade com Baixa Sobrecarga Cognitiva:** Informações críticas (PnL em tempo real, estado do Kill Switch, posições e risco) devem ser visíveis num piscar de olhos, usando tipografia monospace para valores numéricos para evitar que os números 'saltem' na tela.
3. **Segurança Assimétrica (Canal.DASHBOARD):** O frontend obedece à mesma regra constitucional do Telegram (§7.6 e §7.7): pode consultar dados (LEITURA) e acionar paragens de emergência (REDUZ_RISCO), mas **nunca pode aumentar limites de risco remotamente**.
4. **Performance em Tempo Real (Canvas & SSE):** Os gráficos de velas devem usar renderização em Canvas via **TradingView Lightweight Charts**, alimentados por fluxo unidirecional leve via **Server-Sent Events (SSE)** do FastAPI, garantindo 60 FPS estáveis sem travamentos de DOM.

---

## 2. Repositórios Curados e Ferramentas Recomendadas

Para a construção e refinamento da Fase 6, o Claude deve consultar e utilizar os padrões dos seguintes repositórios:

### Design, UI/UX e Estética Premium
* **Leonxlnx/taste-skill (The Anti-Slop Framework for AI Agents):**
  * *Repositório:* https://github.com/Leonxlnx/taste-skill
  * *Como usar:* Injeta regras de design avançadas para a IA. Define hierarquia de cores, espaçamentos consistentes (tokens de 4px/8px), contrastes e tipografia de alto padrão.
* **
extlevelbuilder/ui-ux-pro-max-skill:**
  * *Repositório:* https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
  * *Como usar:* Padrões de ergonomia visual para dashboards com grande volume de dados tabulares e gráficos simultâneos.
* **Jakubantalik/transitions.dev:**
  * *Repositório:* https://github.com/Jakubantalik/transitions.dev
  * *Como usar:* Micro-interações e transições fluidas em CSS/JS. Usado para destacar suavemente quando uma ordem é preenchida, quando o PnL atualiza ou quando um alerta de risco é disparado, sem flashes abruptos.
* **Anthropic Skills (nthropics/skills):**
  * *Repositório:* https://github.com/anthropics/skills
  * *Habilidades aplicáveis:* 
    - rontend-design: Construção de componentes modulares limpos.
    - web-artifacts-builder: Empacotamento de dashboards e previews interativos.
    - rand-guidelines: Padronização de paleta (Dark Slate #0B0E14, verde de lucro #10B981, vermelho de risco #EF4444, acento âmbar #F59E0B).

### Engenharia, Workflow e Persistência
* **obra/superpowers (Já em uso no projeto):**
  * *Repositório:* https://github.com/obra/superpowers
  * *Como usar:* Continuar a metodologia Spec-Driven Development e TDD para a construção do backend do dashboard e testes de API.
* **	hedotmack/claude-mem (Memória Contínua entre Sessões):**
  * *Repositório:* https://github.com/thedotmack/claude-mem
  * *Como usar:* Preserva contexto e decisões arquiteturais entre resets de cota do Claude Code, permitindo que a sessão retome tarefas sem perda de histórico.
* **upstash/context7 (Documentação em Tempo Real para IA):**
  * *Repositório:* https://github.com/upstash/context7
  * *Como usar:* Alimentar o Claude com as APIs e documentação atualizadas de bibliotecas modernas (FastAPI SSE, Lightweight Charts v4+, Tailwind).
* **nthropics/skills (webapp-testing):**
  * *Como usar:* Testes E2E automatizados com Playwright para validar que os gráficos carregam e que os botões do dashboard respondem corretamente sem regressões.

---

## 3. Arquitetura Técnica da Fase 6

`
+-------------------------------------------------------------+
|                       FastAPI Backend                       |
|  - API REST: /api/estado, /api/posicoes, /api/orcamentos    |
|  - SSE Stream: /api/stream (precos 1s, posicoes, alertas)   |
+------------------------------+------------------------------+
                               | Eventos SSE + JSON
                               v
+-------------------------------------------------------------+
|                    Frontend Dashboard (Web)                 |
|                                                             |
|  +-----------------------+   +---------------------------+  |
|  |   Header & Telemetria |   |   TradingView Canvas      |  |
|  |   - Equity total      |   |   - Velas OHLCV (1m/1h/1d)    |  |
|  |   - Quota fees gasta  |   |   - Brackets (TP / SL ATR)    |  |
|  |   - Kill Switch       |   |   - Entradas marcadas         |  |
|  +-----------------------+   +---------------------------+  |
|                                                             |
|  +-----------------------+   +---------------------------+  |
|  |   Livro-Sombra (IA)   |   |   Posicoes & Ordens       |  |
|  |   - Propostas ativas  |   |   - Notional / Alavancagem    |  |
|  |   - Veredictos risco  |   |   - PnL realizado/aberto      |  |
|  |   - Brier Score calib.|   |   - Historico auditavel       |  |
|  +-----------------------+   +---------------------------+  |
+-------------------------------------------------------------+
`

### Componentes Chave da Interface:
1. **Header de Telemetria:**
   - Equity total consolidado, dividido entre Livro Principal () e Fatia Autónoma ().
   - Medidor de Quota Mensal de Taxas (ex: $1.40 / .00 gastas).
   - Botão de emergência **PARAR (Kill Switch)** com confirmação instantânea.
2. **Gráfico Central Interativo:**
   - Integração com lightweight-charts.
   - Alternador de símbolos (BTC, ETH, SOL, BNB) e venues (Spot e Perpétuo).
   - Linhas horizontais dinâmicas: Linha verde (Take Profit), Linha vermelha (Stop Loss), Linha azul (Preço de Entrada).
3. **Painel do Livro-Sombra & Auditoria de IA:**
   - Lista das últimas decisões avaliadas pelo agente.
   - Badge visual: APROVADA (verde), VETADA §1.13 (laranja), VETADA §2 (amarelo), NÃO OPERAR (cinzento neutro).
   - Gráfico de calibração contrafactual (Brier Score acumulado).

---

## 4. Instrução de Arranque para o Claude

Quando a Fase 5 estiver concluída e for altura de iniciar a Fase 6, forneça esta instrução ao Claude:

> *"Inicia a Fase 6 (Frontend & Dashboard). Consulta o guia arquitetural em docs/FASE-6-FRONTEND-DESIGN-E-FERRAMENTAS.md. Utiliza os padrões de design de 	aste-skill e ui-ux-pro-max-skill para garantir uma interface Dark Mode de nível institucional, sem estilo amador/slop, integrando o TradingView Lightweight Charts com streaming SSE do FastAPI e permissões estritas de Canal.DASHBOARD."*
