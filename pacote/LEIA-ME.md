# AlterLife Studio — pacote para o Claude

Preparado em 01/10/2026. Este pacote é um briefing e uma amostra de mídia; não é o aplicativo pronto.

## Como entregar

1. Envie este ZIP ao Claude. Se o ambiente não aceitar ZIP, extraia e entregue primeiro os quatro documentos Markdown, o storyboard JSON e os grids. O vídeo e frames completos são necessários para validação audiovisual; sem eles, o Claude deve registrar essa limitação.
2. Cole a mensagem de MENSAGEM-PARA-CLAUDE.md.
3. Peça apenas etapas 0–1. O objetivo é construir o editor de revisão com o piloto real.
4. Teste a entrega e use docs/STATUS.md para continuar a próxima etapa.

## Ordem de leitura

- 2026-10-01-alterlife-studio-design.md: objetivo, escopo e contratos.
- 2026-10-01-alterlife-studio-claude.md: sequência de construção e critérios de aceite.
- piloto/relatorio_piloto.md: o que foi efetivamente analisado e limites.
- analise-huobao.md: referência de arquitetura e diferenças.

## Piloto

Vídeo de 69,4 s; 12 blocos editoriais aproximados; 31 segmentos de fala automática; 35 frames observados. O JSON usa caminhos relativos a piloto/. Nenhum bloco está aprovado. A transcrição não foi revisada auditivamente e os frames não são imagens-âncora de geração recuperadas.

O vídeo original usa HEVC. Se a reprodução falhar, gerar uma cópia de compatibilidade H.264/AAC mantendo o original. Os relatórios preservam caminhos Windows históricos para rastreabilidade; esses caminhos não devem ser usados como prova de acesso ao computador.

## O que não está neste pacote

Ambientes Python, executáveis de ferramentas, credenciais, cookies, .env, exportação Notion, repositório Huobao e extensão Flow não foram copiados. As integrações locais futuras dependem de inspeção e configuração no computador original. Não considerar a ausência desses itens autorização para reconstruí-los ou contratar APIs.

## Limite de execução

O usuário escolhe como direcionar os créditos de nuvem. Não consumir créditos de geração de mídia ou habilitar APIs pagas automaticamente. O Claude deve informar as capacidades efetivas do ambiente e distinguir arquivo entregue, teste executado e integração ainda não validada.
