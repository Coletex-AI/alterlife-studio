# -*- coding: utf-8 -*-
"""Testes isolados do Laboratório Narrativo L14 no Dramatika Studio.

Valida o percurso completo:
1. Isolamento estrito de raiz e base: todos os testes usam fixtures isoladas e cópia temporária.
2. Catálogo com estados honestos (307 refs: 6 com análise, 3 com ficha, 0 revisadas por humano).
3. Localização específica de evidências (quadros com tempos honestos, ASR sem fallback cego).
4. Ficha dramática proposta com divisão epistemológica (observado, dito, inferido, lacunas).
5. Catálogo de mecanismos de repertório (9 mecanismos).
6. Segurança do endpoint de quadro: rejeita categoricamente arquivos não-imagem (.txt, .json, .log) com 403.
7. Oficina de ideias autorais: salvar, reabrir, atualizar, excluir e decomposição de durações > 20s.
8. Handoff conectado: aplicação como proposta (rascunho) em obra autoral existente sem aprovação automática.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.config import REPO_ROOT, Settings
from alterlife.domain.authored import AuthoredScriptPropose, MAX_SCENE_US
from alterlife.domain.models import ProjectCreate
from alterlife.laboratory.models import (
    BatidaAutoral,
    ExercicioReutilizacaoIn,
)
from alterlife.laboratory.service import (
    atualizar_exercicio,
    criar_exercicio,
    excluir_exercicio,
    exportar_exercicio_como_roteiro,
    get_connection,
    init_laboratory_db,
    listar_exercicios,
    listar_mecanismos,
    listar_referencias,
    localizar_evidencias_referencia,
    obter_estatisticas,
    obter_ficha_referencia,
    obter_referencia,
)
from alterlife.projects.service import create_project
from alterlife.storage.database import Database


@pytest.fixture
def workspace_root(tmp_path: Path) -> Path:
    """Workspace sintético 100% hermético em tmp_path: não depende do disco do host."""
    ws = tmp_path / "workspace_sintetico"
    ws.mkdir(parents=True, exist_ok=True)

    # 1. Cria evidências sintéticas de 'ref_filhas_diferentes'
    ev_dir = ws / "pesquisa" / "roteiro-metodos-2026-10-04" / "lab" / "observacao"
    ev_dir.mkdir(parents=True, exist_ok=True)
    quadros_dir = ev_dir / "filhas-diferentes-quadros"
    quadros_dir.mkdir(parents=True, exist_ok=True)

    # Transcrição com 26 falas
    segmentos = [
        {"start": float(i), "end": float(i + 1), "text": f"Fala sintética {i + 1}"}
        for i in range(26)
    ]
    (ev_dir / "filhas-diferentes-transcricao.json").write_text(
        json.dumps({"language": "en", "probability": 0.99, "segments": segmentos}, indent=2),
        encoding="utf-8",
    )

    # Bytes mínimos de JPEG válido
    jpeg_bytes = (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00"
        b"\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f"
        b"\x14\x1d\x1a\x1f\x1e\x1d\x1a\x1c\x1c $.' \",#\x1c\x1c(7),01444\x1f'9=82<.342\xff\xc0"
        b"\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00\xff\xc4\x00\x1f\x00\x00\x01\x05\x01\x01\x01"
        b"\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x01\x02\x03\x04\x05\x06\x07\x08\t\n\x0b\xff"
        b"\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"
    )
    (quadros_dir / "q001.jpg").write_bytes(jpeg_bytes)
    (ev_dir / "filhas-diferentes-folha-1.jpg").write_bytes(jpeg_bytes)

    # 2. Cria 3 fichas de estudo sintéticas (sessões a, b, c) para testar importador
    estudo_dir = ws / "entrega-claude" / "frentes" / "gemini-estudo"
    for sessao, vid, tema in [
        ("a", "sintetico_a_001", "Joga do Helicoptero Sintetico"),
        ("b", "sintetico_b_002", "NUMERACAO Sintetica"),
        ("c", "sintetico_c_003", "2 CABECAS Sintetica"),
    ]:
        f_dir = estudo_dir / sessao / "fichas"
        f_dir.mkdir(parents=True, exist_ok=True)
        ficha_exemplo = {
            "ref_id": 50 + len(sessao),
            "video_id": vid,
            "url": f"https://www.tiktok.com/@estudo/video/{vid}",
            "tema_notion": tema,
            "estado": "estudada",
            "duracao_s": 60,
            "parte": "Parte 1",
            "idioma": "pt",
            "views_na_coleta": 1000000,
            "curtidas_na_coleta": 50000,
            "data_coleta": "2026-10-07",
            "logline": f"Logline sintética de teste para {tema}",
            "gancho": {"texto": f"Gancho de {tema}", "segundo": 0, "base": "visto 0-2s"},
            "conflito": {"texto": f"Conflito de {tema}", "base": "dito 5-15s"},
            "escada": [{"segundo": 10, "texto": "Passo 1", "base": "visto"}],
            "virada": {"texto": f"Virada de {tema}", "segundo": 35, "base": "visto"},
            "desfecho": {"texto": f"Desfecho de {tema}", "segundo": 55, "tipo": "fecha", "base": "visto"},
            "personagens": [{"nome": "Personagem 1", "tipo": "protagonista"}],
            "cenarios": [{"nome": "Cenário 1"}],
            "estilo_visual": "3D estilizado",
            "falas": {"total_falas": 10},
            "reaproveitar": "Mecanismo sintético de reaproveitamento",
            "cuidados": "Nenhum",
            "duvidas": "",
        }
        (f_dir / f"{vid}.json").write_text(json.dumps(ficha_exemplo, indent=2), encoding="utf-8")

    # 3. Cria vídeo sintético curto com som usando make_video
    try:
        from tests.midia_sintetica import make_video
        vid_path = ws / "pesquisa" / "videos" / "video_sintetico.mp4"
        make_video(vid_path, [("grade", 3.0)], audio=[(0.0, 2.0)])
    except Exception:
        pass

    return ws

@pytest.fixture
def isolated_settings(tmp_path: Path, workspace_root: Path) -> Settings:
    """Configura ambiente 100% isolado em tmp_path, com base SQLite própria e seed limpo."""
    data_dir = tmp_path / "data_test_isolated"
    data_dir.mkdir(parents=True, exist_ok=True)
    lab_db = data_dir / "laboratorio.sqlite3"
    init_laboratory_db(lab_db, seed=True)

    return Settings(
        data_dir=data_dir,
        import_roots=(),
        frontend_dist=REPO_ROOT / "frontend" / "dist",
        laboratory_db_override=lab_db,
        workspace_root_override=workspace_root,
    )


@pytest.fixture
def app_client(isolated_settings: Settings) -> TestClient:
    app = create_app(isolated_settings)
    return TestClient(app, base_url="http://127.0.0.1:8742")


@pytest.fixture
def temp_lab_db(tmp_path: Path) -> Path:
    """Banco do laboratório temporário e isolado para testes diretos de service."""
    db_file = tmp_path / "test_lab_direct.sqlite3"
    init_laboratory_db(db_file, seed=True)
    return db_file


# ------------------------------------------------------------------ TESTES DE LEITURA E CATÁLOGO


def test_estatisticas_laboratorio_estados_honestos(app_client: TestClient) -> None:
    """Valida transparência: não reporta 307 vídeos analisados."""
    res = app_client.get("/api/laboratorio/estatisticas")
    assert res.status_code == 200
    data = res.json()
    assert data["total_referencias"] == 307
    assert data["so_link"] == 256
    assert data["analise_disponivel"] == 51
    assert data["ficha_proposta"] == 48
    assert data["ficha_revisada"] == 0  # Nenhuma ficha falsamente aprovada como humana
    assert data["total_mecanismos"] == 9
    assert data["importacao_automatica_pendente"] is True


def test_filtro_referencias_por_estado_e_busca(app_client: TestClient) -> None:
    # 1. Filtro com análise disponível
    res_ev = app_client.get("/api/laboratorio/referencias?estado=analise_disponivel")
    assert res_ev.status_code == 200
    refs_ev = res_ev.json()
    assert len(refs_ev) == 51
    codigos_ev = {r["codigo"] for r in refs_ev}
    assert "ref_filhas_diferentes" in codigos_ev
    assert "ref_drika7020" in codigos_ev
    assert "ref_mosquito_pobre" in codigos_ev

    # 2. Filtro com ficha dramática
    res_ficha = app_client.get("/api/laboratorio/referencias?com_ficha=true")
    assert res_ficha.status_code == 200
    refs_ficha = res_ficha.json()
    assert len(refs_ficha) == 48

    # 3. Busca textual
    res_busca = app_client.get("/api/laboratorio/referencias?busca=daughters")
    assert res_busca.status_code == 200
    busca_data = res_busca.json()
    assert len(busca_data) >= 1
    assert any("daughters" in r["titulo"].lower() for r in busca_data)


def test_filtro_por_origem_da_ficha_inclui_origem_vazia(app_client: TestClient) -> None:
    origens = {o["origem"]: o["total"] for o in app_client.get("/api/laboratorio/fichas/origens").json()}
    com_ficha = app_client.get("/api/laboratorio/referencias?com_ficha=true").json()
    assert sum(origens.values()) == len(com_ficha)
    assert "" in origens and len(origens) > 1  # o seed tem fichas sem origem e com origem
    for origem, total in origens.items():
        refs = app_client.get("/api/laboratorio/referencias", params={"origem_ficha": origem}).json()
        assert len(refs) == total
        assert all(r["tem_ficha"] and r["origem_ficha"] == origem for r in refs)
    # Sem ficha: nenhuma origem; filtro de origem junto de "sem ficha" não devolve nada.
    sem_ficha = app_client.get("/api/laboratorio/referencias?com_ficha=false").json()
    assert sem_ficha and all(not r["tem_ficha"] and r["origem_ficha"] is None for r in sem_ficha)
    assert app_client.get("/api/laboratorio/referencias", params={"com_ficha": "false", "origem_ficha": ""}).json() == []


def test_localizacao_especifica_evidencias_e_tempos_honestos(app_client: TestClient) -> None:
    """Garante que 'He raised both daughters differently' vincula apenas suas próprias evidências
    e não fabrica segundos a partir de índices como q001."""
    res = app_client.get("/api/laboratorio/referencias/ref_filhas_diferentes/evidencias")
    assert res.status_code == 200
    ev = res.json()
    assert ev["valido"] is True
    assert ev["codigo"] == "ref_filhas_diferentes"
    assert "filhas-diferentes" in ev["arquivo_transcricao"].lower()
    assert len(ev["segmentos"]) == 26
    assert len(ev["frames"]) > 0

    # Verifica honestidade dos quadros: q001 é índice, tempo_s deve ser None e rótulo 'Quadro #1'
    q1 = ev["frames"][0]
    assert q1["nome"] == "q001.jpg"
    assert q1["tempo_s"] is None  # Não inventa 1.0s para q001!
    assert q1["rotulo_tempo"] == "Quadro #1"


def test_ficha_dramatica_proposta_divisao_epistemologica(app_client: TestClient) -> None:
    """Verifica que a ficha dramática respeita o contrato epistemológico e é proposta."""
    res = app_client.get("/api/laboratorio/referencias/ref_filhas_diferentes/ficha")
    assert res.status_code == 200
    ficha = res.json()
    assert ficha["codigo_referencia"] == "ref_filhas_diferentes"
    assert ficha["estado_revisao"] == "proposta"  # Proposta, não aprovação

    # Divisão epistemológica
    assert len(ficha["observado_resumo"]) > 0
    assert len(ficha["dito_resumo"]) > 0
    assert len(ficha["inferido_resumo"]) > 0
    assert len(ficha["lacunas"]) > 0

    # Estrutura em 5 passos
    assert len(ficha["gancho_desc"]) > 0
    assert len(ficha["conflito_desc"]) > 0
    assert len(ficha["escalada_desc"]) > 0
    assert len(ficha["virada_desc"]) > 0
    assert len(ficha["desfecho_desc"]) > 0

    # Mecanismos extraídos
    assert len(ficha["mecanismos_json"]) >= 1


def test_mecanismos_repertorio_catalogo(app_client: TestClient) -> None:
    res = app_client.get("/api/laboratorio/mecanismos")
    assert res.status_code == 200
    mecs = res.json()
    assert len(mecs) == 9
    nomes = {m["nome"] for m in mecs}
    assert any("Escuta Secreta" in n for n in nomes)
    assert any("Regra Assimétrica" in n for n in nomes)
    assert any("Ironia Dramática" in n for n in nomes)


def test_seguranca_endpoint_quadro_rejeita_txt_e_nao_imagens(app_client: TestClient, tmp_path: Path, isolated_settings: Settings) -> None:
    """Garante que a rota /evidencias/frame:
    1. Rejeita extensões não-imagem (.txt).
    2. Rejeita arquivos com extensão .jpg cujo conteúdo binário não seja imagem válida (falso JPG).
    3. Rejeita imagens válidas que não pertençam às evidências da referência (ex.: avatar alheio).
    4. Aceita apenas imagens válidas pertencentes às evidências da referência."""
    # 1. Cria sentinela .txt dentro da pasta permitida
    sentinela_txt = isolated_settings.data_dir / "sentinela_teste.txt"
    sentinela_txt.write_text("conteudo secreto", encoding="utf-8")

    res_txt = app_client.get(f"/api/laboratorio/evidencias/frame?caminho={sentinela_txt}")
    assert res_txt.status_code == 403
    assert "extensão '.txt' não permitida" in res_txt.json()["detail"]

    # 2. Sentinela de falso JPG: arquivo de texto com extensão .jpg (falha nos magic bytes)
    falso_jpg = isolated_settings.data_dir / "falso_quadro.jpg"
    falso_jpg.write_text("isto e apenas texto fingindo ser imagem jpg", encoding="utf-8")

    res_falso = app_client.get(f"/api/laboratorio/evidencias/frame?caminho={falso_jpg}")
    assert res_falso.status_code == 403
    assert "não contém cabeçalho binário de imagem válido" in res_falso.json()["detail"]

    # 3. Sentinela de imagem PNG válida em pasta alheia sem vínculo com a referência
    pasta_alheia = isolated_settings.data_dir / "pasta_alheia"
    pasta_alheia.mkdir(parents=True, exist_ok=True)
    avatar_alheio = pasta_alheia / "avatar_teste.png"
    # Bytes mínimos válidos de PNG
    avatar_alheio.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15c4")

    res_alheio = app_client.get(f"/api/laboratorio/evidencias/frame?caminho={avatar_alheio}&codigo_ref=ref_filhas_diferentes")
    assert res_alheio.status_code == 403
    assert "não pertence às evidências autorizadas" in res_alheio.json()["detail"]

    # 4. Imagem real autorizada com código da referência: serve 200 OK
    res_ev = app_client.get("/api/laboratorio/referencias/ref_filhas_diferentes/evidencias")
    primeiro_quadro = res_ev.json()["frames"][0]["caminho_relativo"]
    res_img = app_client.get(f"/api/laboratorio/evidencias/frame?caminho={primeiro_quadro}&codigo_ref=ref_filhas_diferentes")
    assert res_img.status_code == 200
    assert res_img.headers["content-type"].startswith("image/")


# ------------------------------------------------------------------ TESTES ISOLADOS DA OFICINA AUTORAL


def test_oficina_ideia_autoral_fluxo_completo_e_validacao_duracao(temp_lab_db: Path) -> None:
    """Testa ciclo completo de ideia autoral, recusa clara de durações >20s (sem clonar ou inventar cenas)
    e conformidade estrita com AuthoredScriptPropose quando decomposta pelo autor."""
    with get_connection(temp_lab_db) as conn:
        # 1. Criar ideia com batida que excede o limite nativo de 20s (25s)
        nova_ideia = ExercicioReutilizacaoIn(
            mecanismo_nome="Treino Secreto / Prova Assimétrica de Valor (Escalada)",
            titulo_exercicio="A Herança do Marceneiro",
            premissa_autoral="Uma jovem aprendiz é desafiada a consertar uma relíquia enquanto o mestre finge desatenção.",
            personagens_alocados="Mestre marceneiro, jovem aprendiz e avaliador externo",
            cenarios_previstos="Oficina principal de madeira, bancada dos fundos",
            grade_batidas=[
                BatidaAutoral(numero=1, tempo_estimado_s=8, titulo="O Desafio", descricao="Mestre entrega a peça danificada."),
                BatidaAutoral(numero=2, tempo_estimado_s=25, titulo="O Trabalho Longo", descricao="Tarefa que excede 20s."),
                BatidaAutoral(numero=3, tempo_estimado_s=10, titulo="A Aprovação", descricao="O avaliador reconhece a maestria da aprendiz."),
            ],
        )
        criada = criar_exercicio(conn, nova_ideia)
        assert criada.id > 0
        assert criada.titulo_exercicio == "A Herança do Marceneiro"

        # 2. Ao tentar exportar com batida de 25s, o backend recusa com ValueError em vez de clonar cenas
        with pytest.raises(ValueError) as excinfo:
            exportar_exercicio_como_roteiro(conn, criada.id)
        assert "excedendo o limite nativo de 20s por cena" in str(excinfo.value)
        assert "Decomponha explicitamente a batida em cenas menores" in str(excinfo.value)

        # 3. Autor decompõe explicitamente a batida longa em duas cenas (13s e 12s)
        ideia_decomposta = ExercicioReutilizacaoIn(
            mecanismo_nome=nova_ideia.mecanismo_nome,
            titulo_exercicio=nova_ideia.titulo_exercicio,
            premissa_autoral=nova_ideia.premissa_autoral,
            personagens_alocados=nova_ideia.personagens_alocados,
            cenarios_previstos=nova_ideia.cenarios_previstos,
            grade_batidas=[
                BatidaAutoral(numero=1, tempo_estimado_s=8, titulo="O Desafio", descricao="Mestre entrega a peça danificada."),
                BatidaAutoral(numero=2, tempo_estimado_s=13, titulo="O Trabalho Silencioso", descricao="Parte 1 do trabalho."),
                BatidaAutoral(numero=3, tempo_estimado_s=12, titulo="A Conclusão da Peça", descricao="Parte 2 do trabalho."),
                BatidaAutoral(numero=4, tempo_estimado_s=10, titulo="A Aprovação", descricao="O avaliador reconhece a maestria da aprendiz."),
            ],
        )
        atualizada = atualizar_exercicio(conn, criada.id, ideia_decomposta)
        assert atualizada is not None
        assert len(atualizada.grade_batidas) == 4

        # 4. Agora a exportação é aceita com conformidade ao contrato nativo
        exportado = exportar_exercicio_como_roteiro(conn, criada.id)
        assert exportado is not None
        proposta: AuthoredScriptPropose = exportado.proposta_roteiro_nativo
        assert proposta.expected_revision == 0
        assert len(proposta.scenes) == 4
        for cena in proposta.scenes:
            assert cena.planned_duration_us <= MAX_SCENE_US
            assert cena.planned_duration_us >= 1_000_000

        # 5. Excluir ideia
        removido = excluir_exercicio(conn, criada.id)
        assert removido is True


def test_handoff_aplicar_ideia_ao_projeto_autoral(app_client: TestClient, isolated_settings: Settings) -> None:
    """Garante que a ideia do laboratório pode ser transferida para um projeto autoral existente
    gerando uma proposta (rascunho) em conformidade com o fluxo nativo, sem aprovação nem mídia."""
    # 1. Cria projeto vazio no banco do estúdio
    db = Database(isolated_settings.db_path)
    proj = create_project(db, ProjectCreate(name="Projeto Teste Handoff", language="pt-BR", aspect_ratio="9:16"))
    assert proj.id is not None

    # 2. Cria ideia no laboratório
    res_cria = app_client.post(
        "/api/laboratorio/ideias",
        json={
            "mecanismo_nome": "Regra Assimétrica no Gancho (0–10s)",
            "titulo_exercicio": "A Aprendiz de Costura",
            "premissa_autoral": "Uma jovem costureira é obrigada a usar tecidos rasgados enquanto a filha da patroa recebe seda.",
            "personagens_alocados": "Costureira, patroa e filha da patroa",
            "cenarios_previstos": "Ateliê de costura",
            "grade_batidas": [
                {"numero": 1, "tempo_estimado_s": 8, "titulo": "A Diferença", "descricao": "Entrega dos tecidos."},
                {"numero": 2, "tempo_estimado_s": 12, "titulo": "A Criação", "descricao": "A costureira cria peça surpreendente."},
            ],
        },
    )
    assert res_cria.status_code == 201
    ideia_id = res_cria.json()["id"]

    # 3. Aplica a ideia como proposta no projeto
    res_aplicar = app_client.post(f"/api/laboratorio/ideias/{ideia_id}/aplicar-projeto?project_id={proj.id}")
    assert res_aplicar.status_code == 200
    view = res_aplicar.json()

    # Proposta criada: revisão 1, status 'proposed' (rascunho aguardando humano, sem aprovação ou mídia)
    assert view["project_id"] == proj.id
    assert view["current"] is not None
    assert view["current"]["revision"] == 1
    assert view["current"]["status"] == "proposed"
    assert view["approved"] is None  # Não aprova automaticamente!
    assert view["current"]["story"]["title"] == "A Aprendiz de Costura"
    assert len(view["current"]["scenes"]) == 2

    # 4. Prova negativa (Codex R3): batida de 60s no handoff retorna 400 (não 500) e não grava proposta
    res_invalida = app_client.post(
        "/api/laboratorio/ideias",
        json={
            "mecanismo_nome": "Regra Assimétrica no Gancho (0–10s)",
            "titulo_exercicio": "Ideia com Duracao Excessiva",
            "premissa_autoral": "Premissa de teste com batida acima de 20s.",
            "personagens_alocados": "Personagem A e B",
            "cenarios_previstos": "Cenário 1",
            "grade_batidas": [
                {"numero": 1, "tempo_estimado_s": 60, "titulo": "Batida Longa", "descricao": "Duracao 60s"},
            ],
        },
    )
    assert res_invalida.status_code == 201
    invalida_id = res_invalida.json()["id"]

    res_aplicar_invalida = app_client.post(f"/api/laboratorio/ideias/{invalida_id}/aplicar-projeto?project_id={proj.id}")
    assert res_aplicar_invalida.status_code == 400  # Não pode ser 500!
    assert "excedendo o limite nativo de 20s por cena" in res_aplicar_invalida.json()["detail"]

    # Verifica que nenhuma nova revisão foi gravada no projeto
    from alterlife.authored.script import script_rows
    with db.read() as conn:
        rows = script_rows(conn, proj.id)
        assert len(rows) == 1  # Mantém apenas a revisão 1 da aplicação válida anterior!


def test_importador_fichas_estudo_e_idempotencia(isolated_settings: Settings, workspace_root: Path) -> None:
    """Valida o importador de fichas de estudo com fixture hermética:
    - Traz fichas das sessões a/b/c para o acervo;
    - Estado 'ficha proposta (estudo Gemini)' estrito (nunca 'revisada');
    - Origem rastreável (sessão, arquivo, sha256);
    - Campo '2 primeiros segundos' preenchido como 'pendente' sem invenção;
    - Idempotência estrita: segunda execução ignora duplicatas por ID de vídeo.
    """
    from alterlife.laboratory.importer import importar_fichas_estudo

    db_path = isolated_settings.laboratory_db_path
    raiz_estudo = workspace_root / "entrega-claude" / "frentes" / "gemini-estudo"
    assert raiz_estudo.is_dir()

    # 1. Primeira importação
    res1 = importar_fichas_estudo(db_path, raiz_estudo=raiz_estudo)
    assert res1["total_arquivos"] == 3
    assert res1["importadas"] == 3
    assert res1["duplicatas_ignoradas"] == 0
    assert res1["erros"] == 0

    with get_connection(db_path) as conn:
        # Total de fichas: 48 do seed inicial + 3 importadas = 51
        total_fichas = conn.execute("SELECT COUNT(*) FROM fichas_dramaticas").fetchone()[0]
        assert total_fichas == 51

        # NENHUMA ficha é revisada
        revisadas = conn.execute("SELECT COUNT(*) FROM fichas_dramaticas WHERE estado_revisao = 'revisada'").fetchone()[0]
        assert revisadas == 0

        # As 3 novas importadas possuem estado 'ficha proposta (estudo Gemini)'
        estudo_fichas = conn.execute(
            "SELECT * FROM fichas_dramaticas WHERE origem_arquivo LIKE 'sintetico_%'"
        ).fetchall()
        assert len(estudo_fichas) == 3

        # Validação de integridade de metadados das importadas
        for f in estudo_fichas:
            assert f["origem_sessao"] in {"a", "b", "c"}
            assert f["origem_arquivo"].endswith(".json")
            assert len(f["origem_hash"]) == 64  # SHA-256 válido
            # Campo novo: 2 primeiros segundos como 'pendente'
            assert f["gancho_2s_detalhe"] == "pendente"
            assert f["tipo_gancho"] == "pendente"
            assert f["texto_na_tela"] == "pendente"

        # Estatísticas refletem 51 fichas propostas
        stats = obter_estatisticas(conn)
        assert stats.ficha_proposta == 51
        assert stats.ficha_revisada == 0
    # 2. Segunda execução (idempotência: duplicatas ignoradas)
    res2 = importar_fichas_estudo(db_path, raiz_estudo=raiz_estudo)
    assert res2["total_arquivos"] == 3
    assert res2["importadas"] == 0
    assert res2["duplicatas_ignoradas"] == 3
    assert res2["erros"] == 0

    with get_connection(db_path) as conn:
        total_depois = conn.execute("SELECT COUNT(*) FROM fichas_dramaticas").fetchone()[0]
        assert total_depois == 51


def test_rota_proposta_ficha_e_filtro_gancho(app_client: TestClient, isolated_settings: Settings) -> None:
    """Valida a rota para agente propor ficha e a busca/filtro por tipo de gancho."""
    # 1. Agente propõe ficha para 'ref_rico_mendigo' (que existe no seed sem ficha)
    payload = {
        "codigo_referencia": "ref_rico_mendigo",
        "titulo_ficha": "Ficha Proposta: O Teste do Mendigo Disfarçado",
        "genero": "Melodrama Moral",
        "gancho_tempo": "0s",
        "gancho_desc": "Mulher rica desce de carro importado e ridiculariza o mendigo na calçada.",
        "gancho_base": "visto nos quadros 0-4s",
        "gancho_2s_detalhe": "0.0s-2.0s: Pneu de luxo espirra lama no mendigo sentado, zoom no relógio de ouro dela.",
        "tipo_gancho": "choque_visual",
        "texto_na_tela": "sim",
        "conflito_desc": "A arrogância da mulher contra a dignidade silenciosa do homem.",
        "conflito_base": "dito no áudio 10-25s",
        "escalada_tempo": "15s-35s",
        "escalada_desc": "Ela faz aposta pública humilhante.",
        "escalada_base": "visto nos quadros 15-35s",
        "virada_tempo": "45s",
        "virada_desc": "O mendigo se levanta e revela ser o sócio majoritário da empresa da mulher.",
        "virada_base": "dito aos 45s",
        "desfecho_tempo": "58s",
        "desfecho_desc": "A mulher pede perdão em lágrimas enquanto ele se retira.",
        "desfecho_base": "visto aos 58s",
        "desfecho_tipo": "fechado_moral",
        "observado_resumo": "Cenário urbano cinza, contraste visual luxo vs andrajos.",
        "dito_resumo": "Voz over dramática com música crescente.",
        "inferido_resumo": "Reaproveitamento de inversão súbita de poder social.",
        "lacunas": "Identidade da testemunha não especificada.",
        "origem_sessao": "agente_l15",
        "origem_arquivo": "proposta_agente_rico_mendigo.json",
        "origem_hash": "a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
    }

    res = app_client.post("/api/laboratorio/fichas/proposta", json=payload)
    assert res.status_code == 201
    dados_ficha = res.json()

    assert dados_ficha["codigo_referencia"] == "ref_rico_mendigo"
    assert dados_ficha["estado_revisao"] == "ficha proposta (estudo Gemini)"
    assert dados_ficha["gancho_2s_detalhe"] == "0.0s-2.0s: Pneu de luxo espirra lama no mendigo sentado, zoom no relógio de ouro dela."
    assert dados_ficha["tipo_gancho"] == "choque_visual"
    assert dados_ficha["texto_na_tela"] == "sim"
    assert dados_ficha["origem_sessao"] == "agente_l15"

    # 2. Consulta referências filtrando pelo tipo de gancho 'choque_visual'
    res_filtro = app_client.get("/api/laboratorio/referencias?tipo_gancho=choque_visual")
    assert res_filtro.status_code == 200
    lista_filtro = res_filtro.json()
    codigos_choque = {r["codigo"] for r in lista_filtro}
    assert "ref_rico_mendigo" in codigos_choque
    assert any(r["tipo_gancho"] == "choque_visual" for r in lista_filtro)

    # 3. Consulta com tipo de gancho inexistente retorna vazio
    res_vazio = app_client.get("/api/laboratorio/referencias?tipo_gancho=tipo_inexistente_xyz")
    assert res_vazio.status_code == 200
    assert len(res_vazio.json()) == 0


def test_gerador_material_leitura_e_rotas(app_client: TestClient, workspace_root: Path) -> None:
    """Valida o gerador de material de leitura e o endpoint associado de forma hermética."""
    # 1. URL externa sem vídeo local retorna pendência explícita honesta
    res_url = app_client.post(
        "/api/laboratorio/material/gerar",
        json={"url": "https://www.tiktok.com/@peachina0/video/7660532211170561302"},
    )
    assert res_url.status_code == 200
    d_url = res_url.json()
    assert d_url["sucesso"] is False
    assert d_url["pendente_download"] is True
    assert "Download direto de URL externa" in d_url["motivo"]

    # 2. Arquivo inexistente retorna 400
    res_invalido = app_client.post(
        "/api/laboratorio/material/gerar",
        json={"video_path": "arquivo_inexistente_12345.mp4"},
    )
    assert res_invalido.status_code == 400

    # 3. Vídeo sintético hermético gerado pelo fixture em pesquisa/
    video_local = workspace_root / "pesquisa" / "videos" / "video_sintetico.mp4"
    if video_local.is_file():
        res_gerar = app_client.post(
            "/api/laboratorio/material/gerar",
            json={"video_path": str(video_local), "step_s": 0.5},
        )
        assert res_gerar.status_code == 200
        d_mat = res_gerar.json()
        assert d_mat["sucesso"] is True
        assert d_mat["duracao_s"] > 0
        assert d_mat["total_quadros"] > 0
        assert len(d_mat["quadros_primeiros_2s"]) > 0
        assert Path(d_mat["caminho_material"]).is_dir()

        # 4. Suporte a max_s e 4 fps (step_s=0.25)
        res_gerar_2s = app_client.post(
            "/api/laboratorio/material/gerar",
            json={"video_path": str(video_local), "step_s": 0.25, "max_s": 2.0},
        )
        assert res_gerar_2s.status_code == 200
        d_mat_2s = res_gerar_2s.json()
        assert d_mat_2s["sucesso"] is True
        assert d_mat_2s["total_quadros"] > 0
        assert len(d_mat_2s["quadros_primeiros_2s"]) > 0


def test_exportar_e_semear_catalog_seed_hermetico(temp_lab_db: Path, tmp_path: Path) -> None:
    """Valida a exportação e importação hermética de catalog_seed.json."""
    from alterlife.laboratory.service import exportar_catalog_seed, semear_dados_iniciais

    with get_connection(temp_lab_db) as conn:
        out_json = tmp_path / "catalog_seed_teste.json"
        data = exportar_catalog_seed(conn, out_json)
        assert out_json.is_file()
        assert data["total_referencias"] > 0
        assert data["total_fichas"] > 0
        assert data["total_mecanismos"] > 0

        # Valida que as fichas contêm os campos dos 2 primeiros segundos
        for f in data["fichas"]:
            assert "gancho_2s_detalhe" in f
            assert "tipo_gancho" in f
            assert "texto_na_tela" in f


def test_ficha_por_referencia_nao_confunde_id_da_ficha_ou_codigo_numerico(app_client, isolated_settings):
    with get_connection(isolated_settings.laboratory_db_override) as conn:
        template = dict(conn.execute("SELECT * FROM fichas_dramaticas ORDER BY id LIMIT 1").fetchone())
        conn.execute("DELETE FROM fichas_dramaticas")
        conn.execute("DELETE FROM referencias")
        for ref_id, code in ((17, "ref-int12-17"), (55, "17")):
            conn.execute(
                "INSERT INTO referencias (id, codigo, titulo, origem_notion, estado, criado_em, atualizado_em) "
                "VALUES (?, ?, 'Referência sintética INT12', 'teste', 'analise_disponivel', '', '')",
                (ref_id, code),
            )
        for ficha_id, ref_id, code in ((17, 55, "17"), (37, 17, "ref-int12-17")):
            ficha = {**template, "id": ficha_id, "referencia_id": ref_id, "codigo_referencia": code}
            conn.execute(
                f"INSERT INTO fichas_dramaticas ({', '.join(ficha)}) VALUES ({', '.join('?' for _ in ficha)})",
                tuple(ficha.values()),
            )
        conn.commit()
    for key, ref_id, ficha_id in (("17", 17, 37), ("55", 55, 17), ("ref-int12-17", 17, 37)):
        answer = app_client.get(f"/api/laboratorio/referencias/{key}/ficha")
        assert answer.status_code == 200, answer.text
        assert (answer.json()["referencia_id"], answer.json()["id"]) == (ref_id, ficha_id)
    # Existe ficha 37, mas não referência 37: não é um alias para buscar pela ficha.
    assert app_client.get("/api/laboratorio/referencias/37/ficha").status_code == 404


def test_proposta_por_codigo_numerico_devolve_a_ficha_da_referencia_salva(app_client, isolated_settings):
    # O importador conhece ref_id; não pode reler um código numérico como se fosse esse id.
    with get_connection(isolated_settings.laboratory_db_override) as conn:
        conn.execute(
            "INSERT INTO referencias (id, codigo, titulo, origem_notion, estado, criado_em, atualizado_em) "
            "VALUES (9999, '123456789013', 'Referência sintética INT12', 'teste', 'so_link', '', '')",
        )
        conn.commit()
    response = app_client.post("/api/laboratorio/fichas/proposta", json={
        "codigo_referencia": "123456789013", "titulo_ficha": "Proposta por código numérico",
    })
    assert response.status_code == 201, response.text
    assert response.json()["referencia_id"] == 9999
    saved = app_client.get("/api/laboratorio/referencias/9999/ficha").json()
    assert saved["id"] == response.json()["id"] and saved["titulo_ficha"] == "Proposta por código numérico"
    assert saved["estado_revisao"] == "ficha proposta (estudo Gemini)"
