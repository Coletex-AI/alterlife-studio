"""Vistas de personagem (X02 c2): recorte da folha 16:9 e trava de "vista repetida".

Medido com as imagens reais de Coletex (12/10): a fração de pontos SIFT que casam com a frente por UMA transformação
(mesma pose) foi 0,29 na 3/4 que saiu igual à frente e 0,23 na que girou só ~20°; nos recortes da folha 16:9 foi
0,018 (3/4), 0,011 (perfil) e 0,015 (costas). Acima de ``LIMITE_MESMA_POSE`` a vista é recusada.
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np

LIMITE_MESMA_POSE = 0.12
# Proporções pedidas no botão "Proporção" do Gemini e a tolerância ao conferir a imagem recebida.
PROPORCOES = {"9:16": 9 / 16, "1:1": 1.0, "16:9": 16 / 9}
TOLERANCIA_PROPORCAO = 0.15
VISTAS_DA_FOLHA = ("frente", "tres-quartos", "perfil", "costas")


@dataclass(frozen=True)
class Recorte:
    vista: str
    png: bytes
    caixa: tuple[int, int, int, int]  # x0, y0, x1, y1 na folha


def _decodificar(dados: bytes) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(dados, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("imagem ilegível")
    return img


# Fundo medido na borda da imagem: o Gemini às vezes faz cinza-claro em vez de branco (Georginho, 12/10: borda em
# 209–216; com o corte fixo em 225 a folha inteira virou "1 figura"). O corte acompanha o fundo, nunca acima de 225.
FUNDO_CORTE_MAXIMO = 225
FUNDO_FOLGA = 14
FUNDO_CLARO_MINIMO = 180


def _limiar_do_fundo(cinza: np.ndarray) -> int:
    altura, largura = cinza.shape
    b = max(2, min(altura, largura) // 50)
    borda = np.concatenate([cinza[:b].ravel(), cinza[-b:].ravel(), cinza[:, :b].ravel(), cinza[:, -b:].ravel()])
    referencia = float(np.percentile(borda, 5))
    # Borda escura não é o fundo claro do Gemini (imagem sem fundo, figura encostada na borda): mantém o corte fixo.
    return int(min(FUNDO_CORTE_MAXIMO, referencia - FUNDO_FOLGA)) if referencia >= FUNDO_CLARO_MINIMO else FUNDO_CORTE_MAXIMO


def _mascara(img: np.ndarray) -> np.ndarray:
    """Primeiro plano = tudo que não é o fundo claro e pouco saturado do Gemini (branco ou cinza-claro)."""
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    saturacao = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 1]
    fundo = (cinza > _limiar_do_fundo(cinza)) & (saturacao < 30)
    m = (~fundo).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))


def proporcao_confere(pedida: str, largura: int, altura: int) -> bool:
    alvo = PROPORCOES.get(pedida)
    if alvo is None or not largura or not altura:
        return True
    return abs((largura / altura) / alvo - 1) <= TOLERANCIA_PROPORCAO


def colunas_das_figuras(img: np.ndarray) -> list[tuple[int, int]]:
    """Faixas horizontais ocupadas por figuras, separadas pelas colunas de fundo (não por partes iguais)."""
    m = _mascara(img)
    altura, largura = m.shape
    ocupada = (m.sum(axis=0) / altura) > 0.01
    trechos: list[list[int]] = []
    inicio = None
    for x, cheia in enumerate(ocupada):
        if cheia and inicio is None:
            inicio = x
        elif not cheia and inicio is not None:
            trechos.append([inicio, x])
            inicio = None
    if inicio is not None:
        trechos.append([inicio, largura])
    fenda = max(4, largura // 120)  # fendas estreitas (entre braço e corpo) não separam figuras
    juntos: list[list[int]] = []
    for t in trechos:
        if juntos and t[0] - juntos[-1][1] < fenda:
            juntos[-1][1] = t[1]
        else:
            juntos.append(t)
    return [(a, b) for a, b in juntos if b - a >= largura * 0.04]


def _dividir_nos_vales(img: np.ndarray, colunas: list[tuple[int, int]], alvo: int) -> list[tuple[int, int]]:
    """Faltando figuras, separa a faixa mais larga no vale mais fundo entre dois corpos.

    A sombra no chão liga figuras vizinhas (folha do Maracujá, 12/10: achou 3). Só divide onde o que sobra na coluna
    é uma faixa fina junto ao chão (sombra). Figuras encostadas de verdade (``rfolha.jpg``, vestidos se tocando) não
    são cortadas: continuam recusadas. Cada parte precisa de um corpo (R04, 12/10: três corpos viravam quatro e o
    “perfil” era só chão): sem isso, a divisão para e a folha é recusada.
    """
    m = _mascara(img)
    janela = max(3, m.shape[1] // 200)
    ocupacao = np.convolve(m.sum(axis=0) / m.shape[0], np.ones(janela) / janela, mode="same")
    colunas = list(colunas)
    while 0 < len(colunas) < alvo:
        i = max(range(len(colunas)), key=lambda k: colunas[k][1] - colunas[k][0])
        a, b = colunas[i]
        margem = (b - a) // 5
        miolo = ocupacao[a + margem : b - margem]
        if not len(miolo):
            break
        x = a + margem + int(np.argmin(miolo))
        linhas = np.nonzero(m[:, a:b].any(axis=1))[0]
        topo, chao = int(linhas.min()), int(linhas.max())
        altura = max(1, chao - topo)
        sombra = np.nonzero(m[:, x])[0]
        if len(sombra) and (
            sombra.max() - sombra.min() > SOMBRA_ALTURA_MAXIMA * altura
            or sombra.min() < chao - SOMBRA_FAIXA_DO_CHAO * altura
        ):
            break
        if not all(_tem_corpo(m[:, p:q], altura) for p, q in ((a, x), (x, b))):
            break
        colunas[i : i + 1] = [(a, x), (x, b)]
    return colunas


# Medido na folha do Maracujá: no vale, a sombra ocupa 11 px (1,6% da altura das figuras), a 12% do chão.
SOMBRA_ALTURA_MAXIMA = 0.08
SOMBRA_FAIXA_DO_CHAO = 0.2
# Cada parte de uma divisão precisa de figura com pelo menos esta fração da altura das figuras da faixa.
CORPO_ALTURA_MINIMA = 0.5


def _tem_corpo(parte: np.ndarray, altura: int) -> bool:
    linhas = np.nonzero(parte.any(axis=1))[0]
    return len(linhas) > 0 and int(linhas.max() - linhas.min()) >= CORPO_ALTURA_MINIMA * altura


def recortar_folha(dados: bytes) -> list[Recorte]:
    """As 4 vistas da folha, na ordem frente, 3/4, perfil, costas. ``ValueError`` se não forem exatamente 4."""
    img = _decodificar(dados)
    colunas = _dividir_nos_vales(img, colunas_das_figuras(img), len(VISTAS_DA_FOLHA))
    if len(colunas) != len(VISTAS_DA_FOLHA):
        raise ValueError(f"achei {len(colunas)} figura(s) na folha, não {len(VISTAS_DA_FOLHA)}")
    altura, largura = img.shape[:2]
    m = _mascara(img)
    recortes = []
    for i, (vista, (x0, x1)) in enumerate(zip(VISTAS_DA_FOLHA, colunas, strict=True)):
        ys = np.nonzero(m[:, x0:x1].any(axis=1))[0]
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        margem = max(8, (y1 - y0) // 20)
        # Cada figura termina no meio do vão para a vizinha; sombra ligada tem vão zero.
        esquerda = (colunas[i - 1][1] + x0) // 2 if i else 0
        direita = (x1 + colunas[i + 1][0]) // 2 if i + 1 < len(colunas) else largura
        caixa = (
            max(esquerda, x0 - margem),
            max(0, y0 - margem),
            min(direita, x1 + margem),
            min(altura, y1 + margem),
        )
        ok, png = cv2.imencode(".png", img[caixa[1] : caixa[3], caixa[0] : caixa[2]])
        if not ok:
            raise ValueError("não consegui gravar o recorte")
        recortes.append(Recorte(vista, png.tobytes(), caixa))
    return recortes


def _figura(img: np.ndarray, altura: int = 900) -> np.ndarray:
    m = _mascara(img)
    ys, xs = np.nonzero(m)
    if not len(ys):
        raise ValueError("imagem sem figura")
    g = cv2.cvtColor(img[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1], cv2.COLOR_BGR2GRAY)
    escala = altura / g.shape[0]
    return cv2.resize(g, (max(1, round(g.shape[1] * escala)), altura), interpolation=cv2.INTER_AREA)


def mesma_pose(a: bytes, b: bytes) -> float:
    """Fração (0–1) de pontos que casam entre as duas figuras por uma única transformação: 1 = mesma imagem."""
    ga, gb = _figura(_decodificar(a)), _figura(_decodificar(b))
    sift = cv2.SIFT_create(2000)
    ka, da = sift.detectAndCompute(ga, None)
    kb, db = sift.detectAndCompute(gb, None)
    if da is None or db is None or not len(ka) or not len(kb):
        return 0.0
    pares = cv2.BFMatcher().knnMatch(da, db, k=2)
    bons = [p[0] for p in pares if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
    if len(bons) < 8:
        return 0.0
    pa = np.float32([ka[m.queryIdx].pt for m in bons])
    pb = np.float32([kb[m.trainIdx].pt for m in bons])
    cv2.setRNGSeed(0)  # RANSAC determinístico: o mesmo par sempre dá a mesma fração
    _transf, inliers = cv2.estimateAffinePartial2D(pa, pb, method=cv2.RANSAC, ransacReprojThreshold=12)
    if inliers is None:
        return 0.0
    return float(inliers.sum()) / min(len(ka), len(kb))


def vista_repetida(frente: bytes, vista: bytes) -> tuple[bool, float]:
    fracao = mesma_pose(frente, vista)
    return fracao >= LIMITE_MESMA_POSE, round(fracao, 3)


# X03, fixtures reais de 12/10/2026 (Maracujá + Valquíria): SIFT local, sem exigir uma transformação
# única (a expressão/ângulo muda). Região superior da figura: 45% no corpo, 80% no close/expressão.
# Alegria inconsistente: 0,0205; closes/expressões consistentes: 0,1342–0,3159.
# Corpo consistente (incluindo costas e os recortes com margem corrigida): 0,0131–0,1908. Cor e Laplaciano não
# separaram o defeito dos controles. Estes limites são calibração deste conjunto, não reconhecimento
# facial universal; sem pontos suficientes, não há aprovação automática.
LIMITE_IDENTIDADE_CLOSE = 0.08
LIMITE_IDENTIDADE_CORPO = 0.01
# Cor não detecta a alegria errada, mas evita matches SIFT acidentais entre personagens:
# mesma identidade <= 0,3316; Maracujá × Valquíria nas folhas = 0,8316–0,8848.
LIMITE_DISTANCIA_COR_IDENTIDADE = 0.45
MIN_PONTOS_IDENTIDADE = 8


def _pontos_identidade(dados: bytes, close: bool) -> tuple[list, np.ndarray | None, np.ndarray]:
    img = _decodificar(dados)
    ys, xs = np.nonzero(_mascara(img))
    if not len(ys):
        raise ValueError("imagem sem figura para conferir identidade")
    img = img[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    img = img[:max(1, round(img.shape[0] * (0.8 if close else 0.45)))]
    escala = 600 / img.shape[0]
    img = cv2.resize(img, (max(1, round(img.shape[1] * escala)), 600))
    mascara = _mascara(img) * 255
    pontos, descritores = cv2.SIFT_create(1500).detectAndCompute(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), mascara)
    hist = cv2.calcHist([cv2.cvtColor(img, cv2.COLOR_BGR2HSV)], [0, 1], mascara, [18, 8], [0, 180, 0, 256])
    cv2.normalize(hist, hist, norm_type=cv2.NORM_L1)
    return pontos, descritores, hist


def identidade_confere(frente: bytes, vista: bytes, nome: str) -> tuple[bool, float | None]:
    """Correspondências locais com a frente; ausência de evidência exige revisão, não significa identidade."""
    ka, da, ha = _pontos_identidade(frente, False)
    kb, db, hb = _pontos_identidade(vista, nome == "close" or nome.startswith("expressao-"))
    if da is None or db is None or min(len(ka), len(kb)) < MIN_PONTOS_IDENTIDADE:
        return False, None
    pares = cv2.BFMatcher().knnMatch(da, db, k=2)
    bons = sum(len(p) == 2 and p[0].distance < 0.75 * p[1].distance for p in pares)
    fracao = bons / len(ka)
    limite = LIMITE_IDENTIDADE_CLOSE if nome == "close" or nome.startswith("expressao-") else LIMITE_IDENTIDADE_CORPO
    cor = cv2.compareHist(ha, hb, cv2.HISTCMP_BHATTACHARYYA)
    return fracao >= limite and cor <= LIMITE_DISTANCIA_COR_IDENTIDADE, round(fracao, 4)
