---
name: atualizar-estudio
description: Distinguir atualização de colaborador e aplicação local de integração aceita, conferir pré-requisitos e evidências sem ampliar autorização nem tocar produção por omissão.
---

# Atualizar o Estúdio

Contrato lido: `baixar-ou-atualizar.bat`, `docs/INSTALACAO.md`, `docs/OPERACAO.md` e o atualizador externo `pesquisa/atualizador/atualizar-estudio.ps1`. Não são o mesmo mecanismo. Esta skill não implementa distribuição remota nem autoriza integração.

## Selecionar o percurso

- **Colaborador:** clone de um remoto privado publicado e branch de distribuição escolhida pelo dono. `baixar-ou-atualizar.bat` usa Git/Git Credential Manager da própria pessoa, confere branch, alterações e commits locais, e só aceita fast-forward. ZIP não é cópia atualizável por esse bat. Não criar remoto, publicar branch, convidar contas ou fornecer token como parte da atualização.
- **Instalação local de Coletex:** o script em `pesquisa/atualizador` tem raiz fixa pessoal e executa PARTE1/PARTE2/instância agente. Não é distribuído no clone e usa serviços de produção, backup, migração e avanço da main. É exclusivo do coordenador autorizado após aceite.
- **P65/P63:** ambos os percursos estão limitados a leitura/documentação; merge, push, dados reais, serviços de produção e inicializador normal são proibidos. Pode instalar dependências e compilar o clone, sem usar o atualizador externo.

## Colaborador (somente com autorização de atualizar aquela cópia)

1. Registre remoto/branch/revisão atual, pasta de dados, configuração e dono. Use `docs/INSTALACAO.md`; não copie venv/node_modules/bancos de outra pessoa. Sem remoto publicado, a condição está ausente: não invente URL disponível.
2. Com o Estúdio fechado pelo próprio usuário, execute o bat da cópia conforme `docs/OPERACAO.md`. Pare se houver alterações, conflitos, divergência ou branch desconhecida. Nunca `reset --hard`, `clean`, `stash` automático ou troca silenciosa de branch.
3. Confira saída e revisão recebida. Reinstale pelo lock e recompile pela instalação manual isolada, se este for o ambiente autorizado, ou pelo inicializador normal **somente fora da proibição vigente**. Não iniciar atendente/modelo como efeito implícito.
4. Confira saúde, tipo de revisor, dados preservados, migração e projeto/Biblioteca/fila da instância autorizada. Falha não se mascara com troca de dados. Registre diferença e preserve o backup; não restaurar automaticamente.
5. Extensão .36: primeira recarga é manual pelo usuário. Depois o painel verifica versão em disco e recarrega apenas quando não há fila/inspeção/leitura ativa. Não certificar versão no navegador só pelo manifesto em disco.

## Coordenador local (não executar neste pedido)

Antes: integração **aceita**, autorização expressa, `PARTE1-PARAR-E-ATUALIZAR.ps1`, `PARTE2-CONFERIR.ps1`, `instancia-agente-8799.ps1` no kit; backup/retrato e conferência estrita. O script religa produção e pode instalar/migrar; não rodá-lo como diagnóstico. Main já no alvo retoma religação/conferência, não reaplica PARTE1. Falha em qualquer etapa para e registra, sem restauração automática. Negativa de permissão/classificador para parar serviços não é contornável.

## Saída

Distinguir **preparado → entregue → aceito → aplicado → conferido**, com commit, ambiente, comandos e log. INT9 aplicada pela coordenação não prova atualização remota de colaborador; INT10 em montagem não prova integração aceita. Nesta tarefa a saída válida é instrução e auditoria em leitura; zero atualização executada.
