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


def _mascara(img: np.ndarray) -> np.ndarray:
    """Primeiro plano = tudo que não é o fundo claro e pouco saturado do Gemini."""
    cinza = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    saturacao = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[:, :, 1]
    fundo = (cinza > 225) & (saturacao < 30)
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
    são cortadas: continuam recusadas.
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
        colunas[i : i + 1] = [(a, x), (x, b)]
    return colunas


# Medido na folha do Maracujá: no vale, a sombra ocupa 11 px (1,6% da altura das figuras), a 12% do chão.
SOMBRA_ALTURA_MAXIMA = 0.08
SOMBRA_FAIXA_DO_CHAO = 0.2


def recortar_folha(dados: bytes) -> list[Recorte]:
    """As 4 vistas da folha, na ordem frente, 3/4, perfil, costas. ``ValueError`` se não forem exatamente 4."""
    img = _decodificar(dados)
    colunas = _dividir_nos_vales(img, colunas_das_figuras(img), len(VISTAS_DA_FOLHA))
    if len(colunas) != len(VISTAS_DA_FOLHA):
        raise ValueError(f"achei {len(colunas)} figura(s) na folha, não {len(VISTAS_DA_FOLHA)}")
    altura, largura = img.shape[:2]
    m = _mascara(img)
    recortes = []
    for vista, (x0, x1) in zip(VISTAS_DA_FOLHA, colunas, strict=True):
        ys = np.nonzero(m[:, x0:x1].any(axis=1))[0]
        y0, y1 = int(ys.min()), int(ys.max()) + 1
        margem = max(8, (y1 - y0) // 20)
        caixa = (
            max(0, x0 - margem),
            max(0, y0 - margem),
            min(largura, x1 + margem),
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
