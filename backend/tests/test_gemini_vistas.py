"""X02 c1/c2: pré-voo dos prompts, folha 16:9 recortada e trava de vista repetida, com as imagens REAIS de 12/10.

Fixtures (tests/fixtures/gemini-vistas), todas geradas no Gemini web de Coletex:
- referencia1.jpg: frente da Valquíria (9:16);
- gerado1.jpg: a “3/4” que saiu igual à frente (prompt antigo com a frente anexada e “mantenha exatamente”);
- result45.jpg: o prompt novo na mesma conversa — girou só ~20°, rosto ainda de frente;
- folha16.jpg: folha de 4 vistas com Proporção 16:9 no botão (aprovada por Coletex);
- rfolha.jpg: a mesma folha pedida com o botão em 9:16 (veio espremida);
- folha-sombra.jpg: folha do Seu Maracujá (12/10 10:10) com sombras no chão ligando as figuras;
- folha-valquiria.jpg: folha da Valquíria (12/10 10:13), que já recortava certo.
"""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from alterlife.api.app import create_app
from alterlife.domain.errors import InvalidOperation
from alterlife.library import gemini_web, prevoo, vistas
from test_fila_flow import BASE, FakeExtension
from test_gemini_web import deliver, nxt, sheet
from test_personagens_novos import gemini_package, send

FIX = Path(__file__).parent / "fixtures" / "gemini-vistas"


@pytest.fixture
def setup(settings, monkeypatch):
    monkeypatch.setattr(gemini_web, "PAUSE_SECONDS", 0)
    client = TestClient(create_app(settings), base_url=BASE)
    ext = FakeExtension(client)
    assert ext.pair(client.post("/api/flow-ponte/codigo").json()["code"]).status_code == 201
    return client, ext


def real(name: str) -> bytes:
    return (FIX / name).read_bytes()


# ---------------------------------------------------------------- pré-voo (origem: o texto que sai)

MARACUJA_RECUSADO = (
    "Gere uma imagem nova com a sua ferramenta de geração de imagens. Estilo: fruta viva 3D vinil/massinha "
    "(elenco 02/10). Personagem: Maracujá. Vista: corpo inteiro, de frente, pose neutra. Use a imagem anexada só como "
    "referência de estilo; crie um personagem original, sem copiar o da imagem."
)
VALQUIRIA_34_ANTIGO = (
    "Gere uma imagem nova. Formato vertical 9:16. Personagem original. Vista: corpo inteiro, girado 45 graus (vista "
    "3/4). A imagem anexada é a vista de frente aprovada deste personagem: mantenha exatamente o mesmo rosto, "
    "proporções, cores, roupa e acessórios. Mude só o ângulo ou a expressão pedida."
)


def test_prevoo_recusa_os_prompts_reais_que_falharam():
    maracuja = prevoo.problemas(
        MARACUJA_RECUSADO, referencia="mesmo-personagem", proporcao="9:16", vista="perfil"
    )
    assert any("elenco" in p for p in maracuja) and any("MESMO personagem" in p for p in maracuja)
    antigo = prevoo.problemas(
        VALQUIRIA_34_ANTIGO, referencia="mesmo-personagem", proporcao="9:16", vista="tres-quartos"
    )
    assert any("exatamente" in p for p in antigo) and any("original" in p for p in antigo)
    with pytest.raises(InvalidOperation) as caught:
        prevoo.validar(VALQUIRIA_34_ANTIGO, referencia="mesmo-personagem", vista="tres-quartos")
    assert caught.value.code == "prompt_prevoo"


@pytest.mark.parametrize("texto", [
    "Pedido T52 para a ficha C10 do personagem, com roupa azul e fundo branco.",
    "Use a referência em C:\\Users\\Coletex\\dino1.png para o personagem de roupa azul.",
    "Crie o personagem {nome} com roupa azul e fundo branco liso, corpo inteiro.",
    "Personagem de roupa azul, fundo branco liso, corpo inteiro, formato horizontal 16:9.",
])  # fmt: skip
def test_prevoo_recusa_notas_internas_marcadores_e_proporcao_divergente(texto):
    assert prevoo.problemas(texto, proporcao="9:16")


def test_prevoo_aceita_os_prompts_do_estudio_e_a_vista_3_4():
    for view in gemini_web.DEFAULT_VIEWS + gemini_web.BODY_VIEWS:
        text, aspect = next((t, a) for v, t, a in gemini_web.VIEWS if v == view)
        prompt = gemini_web.view_prompt("character", "3D de animação", "Vilã alta de veludo verde", view,
                                        has_reference=True)  # fmt: skip
        role = "estilo" if view == "frente" else "mesmo-personagem"
        assert prevoo.problemas(prompt, referencia=role, proporcao=aspect, vista=view) == [], (view, prompt)
    folha = gemini_web.view_prompt("character", "3D", "Vilã", "folha")
    assert folha.startswith("Agora faça uma folha de personagem") and "16:9" not in folha


def test_estilo_limpo_ao_gravar_o_candidato(setup):
    client, _ext = setup
    answer = send(client, gemini_package(id="limpo-01", estilo="fruta viva 3D (vinil fosco) (elenco 02/10)"))
    candidate = answer.json()["results"][0]["candidate"]
    assert candidate["style"] == "fruta viva 3D (vinil fosco)"


# ---------------------------------------------------------------- vistas (origem: o fluxo e a trava)


def test_folha_real_tem_4_recortes_e_nenhum_repete_a_frente():
    crops = vistas.recortar_folha(real("folha16.jpg"))
    assert [c.vista for c in crops] == ["frente", "tres-quartos", "perfil", "costas"]
    front = real("referencia1.jpg")
    for crop in crops[1:]:
        assert vistas.vista_repetida(front, crop.png)[0] is False
        assert vistas.vista_repetida(crops[0].png, crop.png)[0] is False
    # Espremida (figuras encostadas): recusada. Separa no máximo o 1º vão (barras dos vestidos, finas como sombra).
    with pytest.raises(ValueError, match=r"achei [12] figura\(s\)"):
        vistas.recortar_folha(real("rfolha.jpg"))


@pytest.mark.parametrize("arquivo", ["folha-sombra.jpg", "folha-valquiria.jpg"])
def test_sombra_no_chao_nao_junta_figuras_da_folha(arquivo):
    # Maracujá (12/10 10:10): a sombra no chão ligava a 1ª à 2ª figura e o recorte achou 3. Valquíria: já passava.
    crops = vistas.recortar_folha(real(arquivo))
    assert [c.vista for c in crops] == ["frente", "tres-quartos", "perfil", "costas"]
    larguras = [c.caixa[2] - c.caixa[0] for c in crops]
    assert max(larguras) < 1.8 * min(larguras)  # nenhuma caixa com duas figuras
    assert [c.caixa[0] for c in crops] == sorted(c.caixa[0] for c in crops)


def _folha_com_sombra(corpos: list[tuple[int, int]]) -> bytes:
    """Caso sintético da R04 (12/10): corpos de y=20 a 170 sobre fundo branco, todos ligados pela sombra do chão."""
    import cv2
    import numpy as np

    folha = np.full((180, 320, 3), 255, np.uint8)
    folha[165:172, 15:305] = 170  # sombra: faixa fina junto ao chão
    for x0, x1 in corpos:
        folha[20:170, x0:x1] = 60
    return cv2.imencode(".png", folha)[1].tobytes()


def test_tres_corpos_ligados_pela_sombra_nao_viram_quatro_vistas():
    # R04: a 3ª divisão caía no vão só de sombra e o “perfil” saía chão de 40×23.
    with pytest.raises(ValueError, match=r"achei 3 figura\(s\)"):
        vistas.recortar_folha(_folha_com_sombra([(20, 80), (120, 180), (220, 280)]))
    crops = vistas.recortar_folha(_folha_com_sombra([(20, 70), (95, 145), (170, 220), (245, 295)]))
    assert [c.vista for c in crops] == ["frente", "tres-quartos", "perfil", "costas"]
    assert all(c.caixa[3] - c.caixa[1] >= 150 for c in crops)  # cada recorte tem um corpo inteiro


def test_vista_igual_a_frente_e_giro_fraco_sao_recusados():
    front = real("referencia1.jpg")
    assert vistas.vista_repetida(front, real("gerado1.jpg"))[0] is True
    assert vistas.vista_repetida(front, real("result45.jpg"))[0] is True  # ~20°: ainda não é 3/4
    assert vistas.vista_repetida(front, front) == (True, 1.0)


def test_proporcao_pedida_confere_com_a_imagem():
    assert vistas.proporcao_confere("16:9", 1024, 572) and vistas.proporcao_confere("9:16", 572, 1024)
    assert not vistas.proporcao_confere("16:9", 572, 1024) and not vistas.proporcao_confere("1:1", 572, 1024)


def test_ficha_com_folha_real_vira_candidato_com_as_vistas_recortadas(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "folha"])
    deliver(ext, nxt(ext)["task"], real("referencia1.jpg"))
    folha = nxt(ext)["task"]
    assert folha["view"] == "folha" and folha["aspect"] == "16:9" and folha["references"] == []
    # O Pro só refaz um resultado: a folha sai no modelo pedido e a extensão faz “Refazer com o Pro”.
    assert folha["model"] == "3.8 Flash" and folha["redo_pro"] is True
    # Pedido 16:9 com a imagem 9:16 (rfolha): proporção errada, volta à fila contando tentativa.
    wrong = deliver(ext, folha, real("rfolha.jpg"))
    assert wrong.status_code == 422 and wrong.json()["detail"]["code"] == "gemini_web_wrong_aspect"
    again = nxt(ext)["task"]
    assert again["id"] == folha["id"] and again["attempt"] == 2
    result = deliver(ext, again, real("folha16.jpg")).json()
    assert result["state"] == "done" and result["candidate_id"]
    candidate = client.get(f"/api/candidatos/{result['candidate_id']}").json()
    views = {v["view"]: v for v in candidate["views"]}
    assert {"frente", "folha", "tres-quartos", "perfil", "costas"} == set(views)
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["requests"][1]["pose_similarity"] < vistas.LIMITE_MESMA_POSE


def test_vista_repetida_pede_uma_vez_com_angulo_forte_e_depois_para_para_coletex(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "tres-quartos"])
    deliver(ext, nxt(ext)["task"], real("referencia1.jpg"))
    first = nxt(ext)["task"]
    retry = deliver(ext, first, real("gerado1.jpg")).json()
    assert retry["state"] == "retry"
    second = nxt(ext)["task"]
    assert second["id"] == first["id"] and second["prompt"].startswith(gemini_web.STRONGER_ANGLE)
    assert second["references"] == [] and second["conversation_url"] == first["conversation_url"]
    parked = deliver(ext, second, real("result45.jpg")).json()
    assert parked["state"] == "review" and "duas vezes" in parked["message"]
    assert nxt(ext)["action"] == "wait"  # nada é gerado de novo sozinho
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    request = saved["requests"][1]
    assert saved["state"] == "failed" and "parado para conferir" in saved["message"]
    assert request["state"] == "review" and request["pose_similarity"] >= vistas.LIMITE_MESMA_POSE
    assert client.get(request["image_url"]).content == real("result45.jpg")
    assert request["prompt_history"][-1]["motivo"].startswith("vista repetida")
    # Coletex decide: revisa o texto e o pedido volta à fila.
    revised = "Agora mostre esta mesma personagem de perfil completo, só um olho visível, corpo inteiro."
    assert (
        client.put(f"/api/gemini-web/pedidos/{request['id']}/prompt", json={"prompt": revised}).status_code
        == 200
    )
    assert nxt(ext)["task"]["prompt"] == revised


def test_folha_sem_4_figuras_para_para_coletex_sem_gerar_de_novo(setup):
    import cv2
    import numpy as np

    client, ext = setup
    made = sheet(client, views=["frente", "folha"])
    deliver(ext, nxt(ext)["task"], real("referencia1.jpg"))
    two = np.full((180, 320, 3), 255, np.uint8)
    two[20:170, 40:120] = 40
    two[20:170, 200:280] = 90
    answer = deliver(ext, nxt(ext)["task"], cv2.imencode(".png", two)[1].tobytes()).json()
    assert answer["state"] == "review" and "achei 2 figura" in answer["message"]
    assert nxt(ext)["action"] == "wait"
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert saved["requests"][1]["state"] == "review" and saved["requests"][1]["image_url"]


def test_falha_de_download_nunca_gera_de_novo(setup):
    client, ext = setup
    made = sheet(client, views=["frente", "folha"])
    task = nxt(ext)["task"]
    message = ("baixar: não consegui baixar a imagem gerada (lh3.googleusercontent.com/gg=s0: Failed to fetch) | "
               "2ª tentativa: Failed to fetch")  # fmt: skip
    answer = ext.post(f"gemini/pedidos/{task['id']}/falha", {
        "kind": "download", "message": message, "account": 0,
        "conversation_url": f"https://gemini.google.com/u/0/app/{made['id']}",
    })  # fmt: skip
    assert answer.json()["state"] == "review"
    assert nxt(ext)["action"] == "wait"
    saved = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert (
        saved["requests"][0]["state"] == "review"
        and "nada foi gerado de novo" in saved["requests"][0]["last_error"]
    )
    assert saved["conversation_url"] == f"https://gemini.google.com/u/0/app/{made['id']}"
    assert saved["requests"][1]["state"] == "cancelled"


def test_criar_ficha_com_descricao_com_nota_interna_e_recusado_na_origem(setup):
    client, _ext = setup
    answer = client.post(gemini_web.SHEETS_PATH, json={
        "name": "X", "style": "3D", "description": "Vilã de veludo (ver T52 e lote 02/10)",
        "reference_base64": base64.b64encode(real("referencia1.jpg")).decode(),
    })  # fmt: skip
    assert answer.status_code == 422 and answer.json()["detail"]["code"] == "prompt_prevoo"
    assert client.get(gemini_web.SHEETS_PATH).json()["sheets"] == []
    assert hashlib.sha256(real("referencia1.jpg")).hexdigest()  # fixture presente


# ---------------------------------------------------------------- T70: fundo cinza e conferir de novo (Georginho, 12/10)


def test_folha_com_fundo_cinza_claro_tem_4_recortes():
    # O Gemini fez o fundo cinza-claro (borda 209–216): com o corte fixo em 225 a folha inteira virava "1 figura".
    crops = vistas.recortar_folha(real("georginho-folha-fundo-cinza.jpg"))
    assert [c.vista for c in crops] == ["frente", "tres-quartos", "perfil", "costas"]
    larguras = [c.caixa[2] - c.caixa[0] for c in crops]
    assert max(larguras) < 1.8 * min(larguras)
    front = real("georginho-frente.jpg")
    assert all(vistas.identidade_confere(front, c.png, c.vista)[0] for c in crops)


def test_conferir_de_novo_libera_a_folha_parada_e_continua_as_vistas_sem_gerar(setup, monkeypatch):
    client, ext = setup
    made = sheet(client, views=["frente", "folha", "close"])
    deliver(ext, nxt(ext)["task"], real("georginho-frente.jpg"))
    original = vistas.recortar_folha
    monkeypatch.setattr(vistas, "recortar_folha", lambda body: (_ for _ in ()).throw(ValueError("achei 1 figura(s) na folha, não 4")))
    answer = deliver(ext, nxt(ext)["task"], real("georginho-folha-fundo-cinza.jpg")).json()
    assert answer["state"] == "review"
    parked = client.get(f"{gemini_web.SHEETS_PATH}/{made['id']}").json()
    assert [r["state"] for r in parked["requests"]] == ["done", "review", "cancelled"]
    folha = parked["requests"][1]["id"]
    # Ainda com o recorte antigo: continua parada, com o motivo, e nada volta à fila.
    still = client.post(f"/api/gemini-web/pedidos/{folha}/conferir-de-novo")
    assert still.status_code == 422 and "Continua parada" in still.text
    monkeypatch.setattr(vistas, "recortar_folha", original)
    ok = client.post(f"/api/gemini-web/pedidos/{folha}/conferir-de-novo")
    assert ok.status_code == 200
    body = ok.json()
    assert body["state"] == "queued" and [r["state"] for r in body["requests"]] == ["done", "done", "queued"]
    task = nxt(ext)["task"]
    assert task["view"] == "close"  # só a vista que faltava; a folha não é pedida de novo
