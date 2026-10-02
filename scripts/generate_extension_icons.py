"""Gera os ícones oficiais da extensão AlterLife Flow alinhados à identidade do Studio."""
from pathlib import Path
from PIL import Image, ImageDraw

ICONS_DIR = Path(__file__).resolve().parent.parent / "extensao" / "alterlife-flow" / "icons"
ICONS_DIR.mkdir(parents=True, exist_ok=True)

# Cores oficiais dos tokens do AlterLife Studio
COLOR_BG = (15, 18, 23)        # #0F1217 - fundo estúdio
COLOR_SURFACE = (22, 26, 33)   # #161A21 - surface 1
COLOR_BORDER = (42, 49, 61)    # #2A313D - borda sutil
COLOR_ACCENT = (122, 167, 255) # #7AA7FF - azul principal do Studio
COLOR_GOLD = (255, 209, 102)   # #FFD166 - ouro/âmbar de destaque
COLOR_WHITE = (231, 234, 240)  # #E7EAF0 - texto/realce
COLOR_DARK = (11, 18, 32)      # #0B1220 - contraste escuro


def render_icon(target_size: int) -> Image.Image:
    # Supersampling 4x para anti-aliasing suave
    scale = 4
    size = target_size * scale
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = int(size * 0.05)
    corner_radius = int(size * 0.22)
    box = [margin, margin, size - margin, size - margin]

    # Fundo: retângulo arredondado do Studio
    draw.rounded_rectangle(box, radius=corner_radius, fill=COLOR_SURFACE, outline=COLOR_BORDER, width=max(1, int(size * 0.02)))

    # Geometria da claquete / clapperboard central
    # Centro da área útil
    cx, cy = size / 2, size / 2

    # Claquete: base retangular
    board_w = int(size * 0.62)
    board_h = int(size * 0.38)
    board_x0 = int(cx - board_w / 2)
    board_y0 = int(cy - board_h * 0.15)
    board_x1 = board_x0 + board_w
    board_y1 = board_y0 + board_h

    # Base da claquete (azul Studio)
    b_rad = max(2, int(size * 0.06))
    draw.rounded_rectangle(
        [board_x0, board_y0, board_x1, board_y1],
        radius=b_rad,
        fill=COLOR_ACCENT
    )

    # Detalhe interno da base: triângulo de 'Play' em contraste escuro
    play_size = int(board_h * 0.52)
    px = int(cx - play_size * 0.35)
    py = int(board_y0 + (board_h - play_size) / 2)
    play_poly = [
        (px, py),
        (px + play_size, py + play_size // 2),
        (px, py + play_size)
    ]
    draw.polygon(play_poly, fill=COLOR_DARK)

    # Barra superior da claquete (inclinada ~12 graus para dar dinamismo)
    bar_w = board_w
    bar_h = int(size * 0.15)
    bar_x0 = board_x0
    bar_y0 = board_y0 - bar_h - max(1, int(size * 0.03))
    bar_x1 = board_x1
    bar_y1 = bar_y0 + bar_h

    # Barra base superior (ouro Studio)
    draw.rounded_rectangle(
        [bar_x0, bar_y0, bar_x1, bar_y1],
        radius=max(2, int(size * 0.04)),
        fill=COLOR_GOLD
    )

    # Listras da claquete (faixas diagonais escuras)
    num_stripes = 4
    stripe_w = int(bar_w / (num_stripes * 2))
    for i in range(num_stripes):
        sx0 = bar_x0 + i * stripe_w * 2 + int(stripe_w * 0.5)
        # Quadrilátero inclinado
        poly = [
            (sx0, bar_y1),
            (sx0 + stripe_w, bar_y1),
            (sx0 + stripe_w + int(bar_h * 0.5), bar_y0),
            (sx0 + int(bar_h * 0.5), bar_y0),
        ]
        # Corta dentro dos limites da barra
        clipped = []
        for x, y in poly:
            cx_pt = max(bar_x0, min(bar_x1, x))
            cy_pt = max(bar_y0, min(bar_y1, y))
            clipped.append((cx_pt, cy_pt))
        draw.polygon(clipped, fill=COLOR_DARK)

    # Reduz com Lanczos para máxima nitidez
    return img.resize((target_size, target_size), Image.Resampling.LANCZOS)


def main():
    for sz in (16, 32, 48, 128):
        icon = render_icon(sz)
        out_path = ICONS_DIR / f"icon-{sz}.png"
        icon.save(out_path, format="PNG")
        print(f"Gerado: {out_path} ({sz}x{sz})")

if __name__ == "__main__":
    main()
