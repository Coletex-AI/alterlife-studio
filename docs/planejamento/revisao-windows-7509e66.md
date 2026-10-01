# Revisão Windows da etapa 3 — 7509e66

Data: 2026-10-01. A etapa 3 foi recebida e revisada, mas não está aceita como concluída. A etapa 4 não deve começar.

## Executado

- Atualização real pelo baixar-ou-atualizar.bat, via cmd.exe: b9a68c9 → 7509e66, retorno 0. Hashes dos arquivos de dados e alterlife.toml iguais antes/depois. Árvore Git limpa.
- Backend: pytest -q --ignore=tests/test_atualizador.py, com FFmpeg Chocolatey no PATH: 358 passaram, 2 falharam, 1 pulado (link simbólico). Os testes do atualizador não foram repetidos.
- Ruff: passou.
- Interface: 103 testes, tipos e build passaram. Há aviso de tamanho de bundle, não erro.
- Playwright no Microsoft Edge: 9 fluxos passaram em 2,5 minutos. vTower/TVideo continuam SIMULADOS nesses E2E.
- Migração numa cópia consistente do banco real: versão 2 → 3; conteúdo das 21 tabelas existentes preservado; backup contém o mesmo conteúdo anterior. Banco real continua na versão 2: não foi migrado por esta revisão.
- Diagnóstico REAL das duas ferramentas: ambas detectadas como disponíveis.
- Transcrição REAL, offline, dos primeiros 12 segundos do piloto via adaptador do estúdio e TVideo: 4 falas, idioma en, cerca de 2,09 s de chamada. Resultado em transcricao-real-12s.json. Não comprova qualidade da transcrição completa.

## P1 — O adaptador do vTower não corresponde à ferramenta instalada

Reprodução direta de run_vtower_download com o link do piloto e destino isolado:

    ToolFailed O vTower falhou: AttributeError 'str' object has no attribute 'parent'

A falha ocorre antes da rede. O adaptador envia `dest` como string de uma pasta. O vTower REAL exige `destino: Path`, indicando o arquivo final, não a pasta. Fonte local: C:/Users/Coletex/Desktop/vtower/backend/vtower/downloader.py.

Contrato real:

    def baixar(url: str, destino: Path, formato: str = FORMATO_PADRAO,
               *, cookiefile: Path | None = None, referer: str | None = None,
               on_progress=None, ydl_factory=None) -> ResultadoDownload:
        destino.parent.mkdir(parents=True, exist_ok=True)
        # outtmpl usa destino.parent / destino.stem; produzido é renomeado para destino

O runner precisa adaptar tipos e significado de destino explicitamente. Criar regressão com o contrato real, e não somente uma ferramenta falsa que aceita string/pasta. Não alterar a instalação do vTower.

## P1 — A promessa de não usar cookies não é garantida

O vTower instalado contém este comportamento:

    cfile = cookiefile
    if cfile is None:
        padrao = Path.home() / "vTower" / ".vtower" / "cookies.txt"
        if padrao.is_file():
            cfile = padrao
    if cfile is not None:
        opts["cookiefile"] = str(cfile)

Esse arquivo padrão EXISTE neste computador. Seu conteúdo não foi lido. A chamada atual falhou antes de chegar a esse trecho, portanto esta revisão NÃO observou cookies usados na rede.

Depois de corrigir o destino, omitir cookiefile ou passar None não garante download público sem cookies. A integração precisa impedir esse fallback com uma abordagem compatível com o contrato, testada com arquivo padrão presente. Não excluir/editar cookies nem vTower; não utilizar credenciais silenciosamente.

## P2 — Testes não isolam a descoberta de ferramentas

`tests/test_importar_video.py::test_link_sem_vtower_configurado_e_indisponivel_e_nada_entra_na_fila`: espera 503, recebeu 202. A fixture Settings preserva tool_search_dirs padrão e encontra o vTower real na Área de Trabalho. O worker deste teste está desligado; não foi comprovado download disparado pelo teste. Isolar descoberta para que os testes não dependam das instalações do usuário.

## P2 — Contrato de codificação da saída do processo

`tests/test_jobs.py::test_subprocesso_com_argumentos_separados_e_saida`: esperava olá, recebeu ol�. `_tail` decodifica UTF-8, mas o Python filho no Windows, sem -X utf8, escreve na codificação local.

Reprodução mínima usando run_process e print(chr(0xE1)): sem -X utf8, saída '\ufffd\r\n'; com -X utf8, '\xe1\r\n'. O runner das ferramentas reais já usa -X utf8; corrigir o teste e/ou explicitar o contrato do executor, sem alegar que isso quebrou o JSON da transcrição real.

## P2 — Capacidades e informações do TVideo real

Fonte local: C:/Users/Coletex/Desktop/Tvideo/tvideo/core/transcriber.py.

    def transcribe_audio(audio_path: Union[str, Path], language: Optional[str] = None) -> Transcript:
        model_size = getattr(config, 'whisper_model', 'base')
        # detecção de CUDA usa ctranslate2.get_cuda_device_count()

O contrato não recebe modelo nem word_timestamps. A transcrição real funcionou, mas método gravado informa model=null, model_requested=base, used_parameters=[audio_path, language], words=null. Isso não comprova seleção de modelo controlada pelo estúdio nem alinhamento por palavra.

- Tornar as capacidades visíveis e restringir perfil preciso se o modelo solicitado não puder ser aplicado; checar apenas que um modelo existe não garante que a ferramenta o usa.
- Preservar distinção entre método solicitado e efetivamente executado, com motivo claro para indisponibilidade de tempos por palavra.
- O diagnóstico usa torch para concluir CPU/CUDA, enquanto este TVideo decide por CTranslate2. Não afirmar dispositivo efetivo com uma detecção incompatível. Esta revisão não mediu o dispositivo efetivamente usado.
- A lista de modelos inclui .bin de ChromaDB e ONNX de outras ferramentas. Filtrar os modelos de transcrição relevantes, evitando apresentá-los como Whisper.

## Escopo pendente

OCR opcional, tradução, sons fora da fala exportados e três vídeos distintos ficaram de fora da entrega. O adendo contempla parte desse trabalho: tratá-lo como pendente/adiado explicitamente, sem afirmar que todos os requisitos da etapa 3 foram cumpridos. A comparação do piloto na nuvem usou falas reaproveitadas ou simuladas em alguns cenários; a comparação humana real completa ainda precisa ser executada.

## Encaminhamento

Corrigir as integrações e regressões, atualizar STATUS/OPERACAO, preservar dados e instalações externas. Entregar pela mesma branch, sem force push. Depois repetir a validação Windows relevante e testar vídeo local/piloto completo antes de download real. Não iniciar etapa 4.
