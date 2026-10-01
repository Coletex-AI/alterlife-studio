# Revisão Windows — etapa 2, a7beead

01/10/2026. Ambas as branches remotas conferidas em a7beead. A cópia local foi atualizada pelo próprio baixar-ou-atualizar.bat, via cmd.exe, usando o acesso Git já configurado: avanço de b9a3d9e até a7beead, retorno 0. Hashes de 44 arquivos em data/ e alterlife.toml iguais antes/depois. Não houve login interativo novo, teste de SmartScreen ou abertura do app pelo atualizador (recusada no teste).

## Verificações

- Frontend: 66 testes, tipos e build passaram. Ruff passou.
- Backend, excluindo tests/test_atualizador.py (já verificado em 38 casos e inalterado nesta entrega): 263 passaram, 1 ignorado por privilégio de symlink, 2 erros de infraestrutura de teste. FFmpeg Chocolatey priorizado na sessão.
- Causa confirmada dos erros: IDs gerados automaticamente incluem bytes da imagem JPEG e fazem PYTEST_CURRENT_TEST exceder 32767 caracteres. Windows rejeita a variável em setup/teardown. Diagnóstico limitado ao teste de formatos com IDs encurtados por plugin em memória: 5 passaram, sem modificar código rastreado. Corrigir IDs no teste, não o comportamento de upload do produto.
- E2E completo Edge: 2 passaram e 1 falhou. O fluxo específico da etapa 2 passou (44,5 s): biblioteca, variantes, imagem sintética, aprovações, prompt, invalidação, atualização por escolha, proposta parcialmente aceita e histórico; auditorias do próprio roteiro passaram. O teste de API também passou.
- O fluxo antigo da etapa 1 falhou logo na auditoria da tela Projetos vazia: axe color-contrast/serious em .btn--primary > span. Repetição do teste original isolado reproduziu a mesma falha. Duas auditorias diagnósticas isoladas com as mesmas verificações iniciais, uma via Node e outra via fixture Playwright, não reproduziram: zero violações antes/depois de aguardar fontes e 400 ms. Origem exata ainda não confirmada; não declarar E2E geral aprovado nem remover a auditoria para obter aprovação.
- Capturas da etapa 2 geradas no Edge em capturas/. Inspecionada a biblioteca em página inteira; fluxos/avisos/abas observáveis. Revisão visual não substitui uso pelo usuário com suas imagens.
- Migração de uma cópia SQLite consistente do banco real: versão 1 → 2; dez tabelas originais idênticas após migração e backup prévio idêntico ao banco de partida. Banco real permanece na versão 1 até abrir o aplicativo. O teste foi concluído com conexões explicitamente fechadas.
- Gancho pytest conferiu o pacote original. Nenhum código do produto ou dado real foi editado e não houve commit/push da revisão. Um teste diagnóstico temporário de contraste foi removido; cópia Git permanece limpa para o atualizador.

## Próximo passo

Usuário pode abrir scripts/iniciar.cmd para experimentar Biblioteca e Prompts; a interface já foi compilada. Na abertura, o app migrará o banco real com backup automático. Antes da etapa 3, corrigir os IDs de imagem e investigar a divergência de contraste no E2E Windows. Mensagem pronta em mensagem-validacao-claude.md. Não iniciar etapa 3 nesta revisão.
