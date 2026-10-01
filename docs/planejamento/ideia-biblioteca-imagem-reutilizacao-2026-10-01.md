# Ideia para evolução da Biblioteca — imagem e reutilização

Solicitada pelo usuário em 2026-10-01. Registro de direção futura; não é autorização para implementar nem para usar serviços pagos. Preservar a sequência atual das fases.

Objetivo: facilitar o cadastro de personagens, cenários e objetos a partir de imagens e reutilizar os mesmos assets em histórias diferentes.

Fluxo proposto: enviar imagem → sugerir tipo de asset e campos visuais → usuário revisar e corrigir → confirmar cadastro → disponibilizar na biblioteca reutilizável.

Requisitos:
- A leitura produz uma proposta editável; não salva nem aprova automaticamente.
- Descrever somente características visíveis. Nome, personalidade, história e características não observáveis ficam para o usuário definir. Campos incertos ficam explicitamente pendentes.
- Preservar a imagem original e a origem da descrição. Uma referência visual não equivale automaticamente a uma imagem-âncora aprovada para geração.
- Separar identidade reutilizável de aparências específicas: roupas, poses, expressões e transformações.
- Permitir adicionar assets existentes a outro projeto; alterações feitas para uma história não devem modificar silenciosamente os demais projetos.
- Exportar e importar um pacote com imagens, descrições, aparências e vínculos, com prévia e resolução de duplicatas antes da confirmação.
- Uma cena com vários itens requer seleção do elemento desejado, sem presumir que a imagem inteira descreve um único personagem ou objeto.

Sequenciamento proposto: primeiro a reutilização e portabilidade da Biblioteca; depois o preenchimento assistido por leitura de imagem quando a integração de visão estiver definida. Não incluir esta ideia como dependência obrigatória da importação de vídeo da etapa 3.

Ainda a definir no desenho detalhado: armazenamento global versus biblioteca por coleção, vínculo ou cópia ao reutilizar, formato portátil e método de visão/custo. Não escolher provedor nem prometer processamento local sem validar viabilidade.