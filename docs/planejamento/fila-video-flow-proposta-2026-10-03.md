# Fila de VÍDEO no Flow pelo mesmo caminho (proposta, 03/10/2026)

> **Implementada na rodada seguinte (03/10/2026), com a estratégia decidida pelo usuário, que muda esta proposta:**
> - **Quadro inicial primeiro:** o vídeo de cada cena parte de um quadro inicial aprovado. Ele é gerado como imagem
>   (grátis) pela fila de imagens, a partir do roteiro de produção, e aprovado na tela da cena.
> - **Frames é o padrão:** o vídeo usa **Frames**, com o quadro como **Início** (e o final como **Fim**, se houver).
>   Elementos fica como alternativa.
> - **Configuração:** sempre **720p** e x1. Modelo e duração são escolhidos ao criar a fila.
> - **Custo:** sai da tabela (Omni 1.1 Flash 4/6/8/10 s = 7/10/12/15; Veo 3.1 Lite/Fast/Quality 8 s = 10/20/100). É
>   mostrado antes e conferido com o rótulo do Flow antes de iniciar e antes de cada envio; diferente → pausa sem
>   enviar.
> - **Arquivo:** o MP4 é conferido por ffprobe (contrato), e a montagem fica com o áudio original.
>
> O que segue é o texto da proposta, como foi escrito. O estado e os testes estão no `STATUS.md` (seção “Quadro
> inicial da cena e fila de vídeo em Frames”) e na seção da extensão em `extensao/LEIA-ME.md`.

**Objetivo:** gerar no Flow os vídeos das cenas a partir dos **pacotes de vídeo** do estúdio, como a fila de imagens já
faz com os pacotes de imagens. O caminho é o mesmo: **modo direto** (Agente desligado), **entrada confiável** (Enter
pelo `chrome.debugger`) e **pertencimento pelo histórico** da mídia. Cada vídeo volta como resultado da cena, “a
revisar”. Nada é aprovado sozinho e nada é enviado sem você iniciar. Esta proposta não altera código.

## 1. O que já existe e é reaproveitado

**Fila de imagens:** primeiro envio 100% automático no Flow real em 03/10/2026, na fila `7253b692` (ver o
[documento da integração](integracao-flow-pacotes-2026-10-03.md), seção 9). A fila de vídeo reaproveita dela:
- **Leitura da caixa antes de iniciar:** modelo, formato, quantidade, Agente e custo indicado. O gatilho só abre para
  ler e a leitura é reaproveitada.
- **Anexos conferidos passo a passo:** nome exato no projeto; senão, subir por soltar, colar ou “Enviar mídia”
  capturado.
- **Envio e conclusão:**
  - texto conferido no estado do editor;
  - Enter confiável;
  - “não aceito” sem gasto e limpeza da caixa;
  - linha de base da grade e só blocos novos;
  - histórico com o texto completo e os anexos na ordem;
  - download pelo endereço exibido;
  - tempos e SHA-256.
- **Travas:**
  - qualquer falha pausa, sem “Tentar novamente”;
  - conferência da grade antes de enviar de novo um “não aceito”;
  - a página **Fila do Flow**, o indicador no topo e o andamento na tela da cena.

**Pacote de vídeo das cenas** (Produção/Esteira, `FlowExport` com `media_kind = video`). Um item por cena traz:
- o texto aprovado da cena (sem falas nem metadados);
- as imagens do elenco por aparência (`reference_versions`), com o limite do modelo aplicado (`excluded_references`);
- a duração planejada (`planned_duration_us`) e o ajuste ao modelo (`duration_fit`: cabe, acima do confirmado, não
  cabe);
- o frame de composição (só guia; hoje não vai ao Flow);
- o aviso de pacote desatualizado.

O retorno de vídeo, a revisão audiovisual (provisório × concluído) e a montagem sobre o áudio original já existem.

## 2. O que a investigação no Flow real mostrou sobre vídeo (`entrega-claude-flow`)

- **Configurações:**
  - caminho: Gatilho → **Vídeo**, sub-modo **Elementos** (as imagens anexadas entram como elementos) ou **Frames**
    (quadro inicial/final);
  - só Elementos foi gerado;
  - resolução **360p**, duração **4 s**, formato **9:16**, quantidade **x1**;
  - modelo indicado no resultado: **Omni 1.1 Flash**.
- **Custo:** a interface indicou **4 créditos por envio**, antes do clique, nos dois ensaios. O saldo não foi auditado.
- **Os dois ensaios:** um só com texto e um com **1 imagem** anexada pelo seletor de recursos (“Incluir no comando”).
  Ambos concluíram na grade (`flow-video-tile img`, alt “Miniatura do vídeo gerada”).
- **Editor do vídeo:** abriu com histórico (comando e imagem anexada), reprodução, linha do tempo, “Salvar frame”,
  “Adicionar clipe” e “Descreva como editar este vídeo…”. Nada disso foi usado.
- **Download:** “**360p** Tamanho original” (o usado). O menu também ofereceu **270p GIF animado** e **720p
  Aprimorada**; não se sabe se o 720p gasta crédito.
- **Arquivos:** MP4 **360×640**, trilha de vídeo de **4 s**, com **trilha de áudio** (não avaliada).
- **Limites do que se sabe:**
  - uma miniatura sozinha não prova que o MP4 é recuperável;
  - o tempo de geração não foi medido;
  - x2–x4, Frames, durações maiores e 720p como configuração de geração não foram testados.

## 3. Como a fila de vídeo funcionaria

1. **Origem:**
   - **Onde:** na **Fila do Flow**, “Fila de vídeo a partir de um pacote”; ou “Gerar vídeo no Flow” no cartão do
     pacote de vídeo (Produção) e na tela da cena.
   - **O que se escolhe:** o pacote, as cenas (as desatualizadas não entram), o esperado (Vídeo, sub-modo, modelo,
     resolução, **duração**, 9:16, quantidade) e os envios por cena.
   - **Criar não envia.**
2. **Leitura da caixa:**
   - a extensão lê no Gatilho, na aba Vídeo: sub-modo, modelo, resolução, duração, formato, quantidade e o **custo
     indicado**;
   - a fila mostra tudo antes de iniciar; “Iniciar” exige a leitura conferindo e a confirmação de gasto;
   - o custo de vídeo é o ponto crítico: **4 créditos por envio** no único caso visto. Custo diferente do mostrado ao
     iniciar → pausa sem enviar.
3. **Duração, a regra mais importante:**
   - a duração escolhida no Flow é comparada com a duração planejada da cena (`duration_fit`);
   - **não envia** cena que não cabe, a menos que você tenha decidido antes como resolver: dividir a cena, aceitar um
     corte, ou gerar mais curto e completar na montagem. A Esteira já registra essa decisão por cena;
   - a fila nunca escolhe a duração sozinha.
4. **Anexos:**
   - as imagens aprovadas do elenco desta cena, na ordem do pacote, pelo mesmo caminho conferido (nome exato com hash →
     subir → +1 anexo e carregado);
   - o máximo vem do modelo: hoje é desconhecido para vídeo, e o pacote já corta e avisa (`excluded_references`);
   - em **Frames**, o anexo vai para quadro inicial/final. É um caminho diferente, a inspecionar antes (seção 4).
5. **Envio:** texto inteiro da cena conferido no editor; Enter confiável; “não aceito” sem gasto e limpeza da caixa;
   nada é reenviado.
6. **Conclusão e pertencimento:**
   - só `flow-video-tile` novos, fora da linha de base;
   - o bloco tem de estar sem progresso e com a miniatura carregada;
   - no editor do vídeo, o histórico precisa trazer o texto completo da cena e os anexos na ordem, e “Baixar mídia”
     precisa estar disponível;
   - fica registrado o id do editor e o id do arquivo de vídeo (a conferir onde aparece, seção 4).
7. **Download e contrato próprio de vídeo:**
   - **Fonte:** o endereço do MP4 efetivamente exibido no editor (ou o “Tamanho original” do menu, se o endereço não
     estiver no DOM). Nunca a miniatura, nunca o GIF.
   - **O que o estúdio confere:**
     - `video/mp4`;
     - duração pelo ffprobe, dentro de uma tolerância da duração escolhida;
     - resolução esperada (360×640 em 360p 9:16);
     - presença da trilha de áudio, registrada;
     - SHA-256.
   - Arquivo fora do contrato → resultado não conforme, a revisar. Nunca vira aprovado.
8. **Importação e revisão:**
   - o vídeo entra como resultado da cena (`AL-<pacote>-<cena>_tentativa<k>.mp4`), “a revisar” na tela da cena;
   - a revisão audiovisual e a política de áudio da cena (áudio original × áudio do Flow) seguem como hoje. **O áudio
     do Flow não substitui o áudio original sem a sua decisão.**
9. **Erros e tempos:**
   - recusa, falha, cota ou alerta → pausa com o motivo;
   - sem espera fixa: observação longa (vídeo demora mais) e “incerto” no fim;
   - tempos registrados: clique, aceite, primeiro bloco, conferência e download.

**O que muda no código (estimativa):**
- **Estúdio:**
  - tabela da fila com `media_kind`, ou fila de vídeo separada;
  - esperado de vídeo (sub-modo, resolução, duração);
  - conferência de duração e o contrato MP4 com ffprobe na importação.
- **Extensão:**
  - seletores de `flow-video-tile`, da aba Vídeo do gatilho e do editor de vídeo;
  - download de MP4 pelo service worker (host a confirmar);
  - observação mais longa.
- **Interface:** “Gerar vídeo no Flow” nos pacotes de vídeo e na cena, e o esperado de vídeo no painel.

## 4. O que falta inspecionar (sem gerar: inspeção só de leitura, com o menu aberto)

- **Modelos de vídeo:** a lista completa no Gatilho → Vídeo (além do Omni 1.1 Flash) e o que cada um aceita.
- **Durações:** quais existem além de **4 s** (o menu as mostra) e o **custo indicado para cada duração**, resolução e
  modelo. O menu mostra o custo antes do envio: dá para montar a tabela sem gastar.
- **Limite de referências** em Elementos (quantas imagens a caixa aceita) e como **Frames** recebe o quadro inicial e
  o final.
- **Resolução:** se **720p** existe como opção de geração (e quanto custa) ou só como download “Aprimorada” (e se esse
  download gasta).
- **Onde está o arquivo:** o endereço do MP4 no editor de vídeo (host, assinado ou não, id do arquivo) e se o service
  worker da extensão consegue baixá-lo. Hoje a permissão é só para `flow-content.google/image/…`.
- **Áudio:** se o vídeo sempre vem com áudio e se há opção de desligar.
- **Conclusão do vídeo:** o progresso e o sinal de fim no `flow-video-tile` (para observar sem espera fixa).

**A primeira geração de vídeo pela fila** deve ser um teste de 1 cena, 4 s, 360p, com custo conferido e saldo
anotado antes e depois, como foi feito com a imagem.

## 5. O que você precisa decidir antes

1. **Aprovar os prompts das cenas 06–08.** Foram atualizados e estão sem aprovação; sem aprovação, o pacote de vídeo
   não sai.
2. **Exportar o pacote de vídeo** dessas cenas, depois das imagens que elas usam estarem aprovadas (ou em uso
   provisório decidido).
3. **Duração:** para cada cena mais longa que a duração disponível, como resolver (dividir, cortar ou completar na
   montagem). A Esteira mostra quais não cabem.
4. **Modo e qualidade:** Elementos ou Frames; 360p ou 720p (depois de saber o custo); modelo.
5. **Áudio:** manter o áudio original na montagem (o padrão atual) ou usar o do Flow em alguma cena.
6. **Orçamento:** quantos créditos por cena e por rodada (ex.: 1 envio por cena até revisar).
