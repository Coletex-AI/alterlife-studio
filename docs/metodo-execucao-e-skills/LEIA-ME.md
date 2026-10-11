# Método de execução e skills — registro (início em 05/10/2026)

Direção de Coletex em 05/10/2026 (`entrega-claude/PLANO-METODO-SKILLS-E-EXECUTOR-ANTIGRAVITY-2026-10-05.md`):
- Claude registra como constrói cada projeto, autoral ou baseado em referência.
- Os procedimentos que se provarem viram skills portáveis.
- Com elas, o Antigravity/Gemini é preparado como executor futuro.

Por enquanto, Claude continua conduzindo a pesquisa, o roteiro e a implementação.

**Estado em 11/10/2026 (P63, base INT10 `b078dea`):**
- registros históricos preservados;
- 12 skills externas inventariadas em [AUDITORIA-INT9-INT10.md](AUDITORIA-INT9-INT10.md), com trechos obsoletos marcados;
- quatro skills do executor versionadas nesta pasta: [pedidos](skills/atender-pedidos/SKILL.md),
  [ficha](skills/ficha-influencer-automatica/SKILL.md), [troca Flow](skills/trocar-pessoa-flow/SKILL.md) e
  [atualizador](skills/atualizar-estudio/SKILL.md);
- galeria na interface e instalação/avaliação ampla no Antigravity **não comprovadas**; não confundir
  instrução entregue com executor certificado. A auditoria propõe encerramento explícito desse limite.
- P56 (INT13) trouxe outra cópia da skill do atendente, com o contrato de `video_review`, em
  `skills/dramatika/ficha-influencer-automatica/SKILL.md`; integração exercitada em cópia com modelo simulado;
  capacidade do Gemini medida separadamente, não aprovação automática. As duas cópias ainda não foram unificadas.

“Treinamento” aqui quer dizer instruções, exemplos, exercícios e revisão dos resultados. Não é ajuste de pesos do
modelo. Ter uma skill não prova qualidade e não concede ferramenta nem autorização.

## Onde fica cada coisa

| Caminho | O que guarda |
|---|---|
| `docs/metodo-execucao-e-skills/` (esta pasta, versionada no repositório) | Registros por projeto, exercícios e procedimentos candidatos, em texto |
| `pesquisa/` (pasta de trabalho **fora** do repositório, sem versão) | Artefatos pesados: cópias de dados, capturas, scripts de ensaio, transcrições. Os registros apontam para ela pelo caminho, sem copiar |
| `estudio/skills-dramatika/<nome>/SKILL.md` (fora do Git do app) | Coleção compartilhada existente; preservada em leitura nesta rodada, com inventário e obsolescências na auditoria |
| `docs/metodo-execucao-e-skills/skills/<nome>/SKILL.md` | Fonte versionada das quatro skills do executor entregues em P63; não instala automaticamente no cliente |
| Instalação no Antigravity (não comprovada) | Adaptador separado do método; não presumir formato suportado nem instalação porque o arquivo existe |
| `skills/dramatika/<nome>/SKILL.md` (raiz do repositório, P56) | Cópia da `ficha-influencer-automatica` com o parecer de vídeo (`video_review`); unificar com a versão acima. Não concede autorização nem prova capacidade do modelo |

**Por que aqui, e não em `pesquisa/metodo-execucao-e-skills/`:** o plano de 05/10 pedia a pasta central “no
repositório”. A `pesquisa/` de hoje fica fora do Git, e o registro precisa de histórico de versões para comparar
execuções. Os artefatos pesados continuam na `pesquisa/`.

```
docs/metodo-execucao-e-skills/
├── LEIA-ME.md                     este arquivo: regras e modelo do registro
├── procedimentos-candidatos.md    o que pode virar skill, com evidência e estado
├── projetos/                      um registro por projeto (autoral ou por referência)
└── exercicios/                    exercícios delimitados para o executor futuro
```

## Regras do registro

1. **Evidência ou “não registrado”:**
   - todo passo, prompt, ferramenta ou resultado aponta para o arquivo, commit, id ou captura que o comprova;
   - trabalho anterior sem registro fica **“não registrado”**, sem reconstrução por memória.
2. **Prompts exatos:** o texto vai por inteiro ou por arquivo com SHA-256. Paráfrase não é prompt.
3. **Skills:**
   - registrar nome, origem e versão da skill **realmente invocada**, ou “nenhuma”;
   - ler uma skill ou citá-la num estudo não conta como uso.
4. **Modelo:**
   - só o que foi observado na própria execução (o id informado pela ferramenta, ou o do próprio Claude na sessão);
   - a designação dada por alguém não prova a configuração daquela execução.
5. **Simulado × real:**
   - “cópia”, “sintético” ou “simulado” é diferente de “real no principal” ou “Flow real”;
   - teste não executado não passou.
6. **Sem credenciais nem raciocínio privado:** registrar razões operacionais e evidências.
7. **Quando atualizar:** ao encerrar cada etapa e logo depois de uma falha relevante. Fora disso, não registrar a cada
   ação, para não virar burocracia.
8. **Sem sucesso antecipado:** etapa não executada recebe o estado “não iniciada”.

**Estados de uma etapa:**
- não iniciada;
- planejada;
- em andamento;
- simulada (cópia ou sintético);
- real;
- falhou;
- corrigida;
- aceita por Coletex;
- reconstruída de registro (anterior a 05/10, com a fonte citada).

## Modelo do registro de projeto

```markdown
# <Projeto> — registro do método

**Tipo:** autoral | por referência. **Estado:** <etapa atual>. **Última atualização:** <data> (<commit>).

## Objetivo e entrada
Briefing, público, formato, duração, método escolhido, limites de produção; referência (opcional no autoral).

## Fontes e estado inicial
Projeto (id), arquivos e versões (sha/commit), cenas/tempos, aprovações existentes, dúvidas.
Distinguir: original · adaptação · observação · proposta.

## Etapas
| # | Etapa | Estado | Via (interface/MCP/script) | Entrada → saída | Critério para avançar | Evidência |

## Prompts, ferramentas e skills
Texto exato (ou arquivo + SHA-256), parâmetros, modelo conhecido, ferramenta e versão, skill realmente usada ou “nenhuma”.

## Decisões
| Decisão | Motivo breve | Alternativa relevante | Quem decidiu | Interpretação criativa? |

## Qualidade, falhas e correções
Resultado conferido · defeito · reprodução · correção · nova verificação (simulado × real).

## Continuidade e retomada
Assets e revisões usados, dependências, pacotes desatualizados, **ponto de retomada**, próximos passos.

## Autorização
Escopo delegado, ações permitidas, gastos autorizados, decisões pendentes.
```

## Da prática à skill

1. **Registrar** os próximos projetos (esta pasta).
2. **Consolidar** em `procedimentos-candidatos.md` o que se repetiu com resultado aceito.
3. **Escrever a skill em rascunho:**
   - instruções curtas com entradas, etapas, saídas esperadas, conferências e tratamento de falhas;
   - exemplos longos em referências;
   - versões das ferramentas e limites.
4. **Exercício delimitado com o Antigravity** (`exercicios/`):
   - executar sem e com a skill, sobre os mesmos materiais;
   - a resposta de Claude **não** vai ao executor durante o exercício; depois, serve de referência de revisão, também
     sujeita a conferência;
   - incluir uma referência nova, para ver se o executor não só repete o exemplo.
5. **Avaliar:**
   - fatos conferidos na fonte, cobertura, personagens, falas, continuidade e dúvidas;
   - alterações indevidas e esforço de correção;
   - na criação: clareza, voz, coerência e viabilidade, preservando alternativas válidas.
6. **Ampliar a autonomia só depois do aceite do recorte:**
   - primeiro, execução supervisionada no fluxo real;
   - MCP e interface validados separadamente: chamar a API não prova que a tela funciona.

Estado de uma skill: **rascunho → em teste → validada** (com a data da última validação e os agentes/modelos
ensaiados). As dez skills GENAI-V1 são referências a avaliar, não método aprovado.

## Galeria de skills (futuro)

Fica junto da área de agentes, conexão e automação já planejada, com nome e navegação a propor a Coletex. Não é
outra aba no Roteiro ou na Cena.

**O que deve responder:** para que serve, quando usar, versão, estado, requisitos, agentes e modelos ensaiados,
exemplos, limites conhecidos e última validação.

**O que não significa:** estar na galeria não quer dizer instalada, conectada ou autorizada. Também não haverá um
segundo mecanismo de propostas e aprovações sem antes mapear o que o estúdio já oferece.
