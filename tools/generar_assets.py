"""Genera el pixel art original de Crystal Survivor en assets/images/.

Cada imagen se dibuja a resolución nativa (1 píxel = 1 píxel de arte) y el juego la escala
por múltiplos enteros sin suavizado. El resultado es determinista: ejecutar el script de nuevo
produce los mismos PNG.

Uso desde la raíz del proyecto:
    .\\.venv\\Scripts\\python.exe tools\\generar_assets.py
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path
from random import Random

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pygame

from view import FONT_CELL, FONT_CHARS

OUT = ROOT / "assets" / "images"

# Paleta común. Azules fríos para la caverna, marfil para el héroe, turquesa para lo que se
# recoge y coral sobre negro violáceo para lo que hay que esquivar.
PALETTE = {
    "O": "#141a33",  # contorno general
    "C": "#efe6cf",  # capa marfil
    "H": "#fffaf0",  # brillo de la capa
    "S": "#b9aa8c",  # sombra de la capa
    "s": "#857761",  # sombra profunda de la capa
    "F": "#d89a6a",  # piel
    "f": "#9a6347",  # piel en sombra bajo la capucha
    "E": "#1a1430",  # ojos del explorador
    "B": "#5b3f36",  # botas
    "b": "#7a5a3e",  # cinturón
    "d": "#3b2f45",  # interior en sombra de la capucha
}
SHADOW_PALETTE = {
    "X": "#ff6f61",  # punta de púa coral
    "R": "#b8365a",  # borde carmesí, visible también sobre los bordes oscuros
    "K": "#24133a",  # cuerpo
    "k": "#3a1f5c",  # reflejo interior del cuerpo
    "E": "#ff6f61",  # ojo coral
    "W": "#ffe3d8",  # brillo del ojo
}
CRYSTAL_PALETTE = {
    "O": "#0b3a46",  # contorno
    "H": "#f0fffc",  # destello
    "L": "#9ff9ea",  # cara iluminada
    "T": "#3fe0c5",  # turquesa
    "D": "#1a9fa8",  # cara en sombra
    "M": "#106278",  # arista profunda
}

# Explorador visto desde arriba y de frente. 16 × 16, el cuerpo ocupa 14 columnas (28 px a escala 2).
EXPLORER_BODY = [
    "......OOOO......",
    "....OOHCCCOO....",
    "...OHHCCCCCSO...",
    "..OHCCCCCCCCSO..",
    "..OCCddddddCSO..",
    "..OCdfFFFFfdSO..",
    "..OCdFEFFEFdSO..",
    "..OCddFFFFddSO..",
    "..OCCCddddCCSO..",
    ".OCHCCCCbCCCSSO.",
    ".OCHCCCCCCCCSSO.",
    ".OCCCCbbbbCCSSO.",
]
# El bajo de la capa se balancea hacia el pie que avanza.
EXPLORER_HEM = {
    "quieto": [".OCCCCCCCCCSSsO.", "..OOCCCCCCSSsO.."],
    "paso_1": ["OCCCCCCCCCSSsO..", ".OOCCCCCCSSsOO.."],
    "paso_2": ["..OCCCCCCCCCSSsO", "...OOCCCCCCSSsO."],
}
EXPLORER_FEET = {
    "quieto": ["...OBBO..OBBO...", "...OOOO..OOOO..."],
    "paso_1": ["..OBBO...OOOO...", "..OOOO.........."],
    "paso_2": ["...OOOO...OBBO..", "..........OOOO.."],
}

# Sombra con ocho púas. 15 × 15: el diámetro coincide con el radio de colisión 15 a escala 2.
SHADOW = [
    ".......X.......",
    ".X.....R.....X.",
    "..R...RKR...R..",
    "...RRRKKKRRR...",
    "...RKKKkKKKR...",
    "..RKKkkkkkKKR..",
    ".RKKEWkkkEWKKR.",
    "XRKKEEkkkEEKKRX",
    ".RKKKKkkkKKKKR.",
    "..RKKKKKKKKKR..",
    "...RKKKKKKKR...",
    "...RRRKKKRRR...",
    "..R...RKR...R..",
    ".X.....R.....X.",
    ".......X.......",
]

# Cristal facetado. 11 × 13: 22 px de ancho a escala 2, igual que el diámetro de colisión.
CRYSTAL = [
    ".....O.....",
    "....OHO....",
    "...OHLTO...",
    "..OHLLTDO..",
    ".OHLLTTDDO.",
    "OHLLLTTDDDO",
    "OTTTTTDDDMO",
    ".OTTTTDDMO.",
    ".OTTTDDDMO.",
    "..OTTDDMO..",
    "...OTDMO...",
    "....ODO....",
    ".....O.....",
]

# Reloj de arena para el marcador.
HOURGLASS = [
    "OOOOOOO",
    "OCCCCCO",
    ".OTTTO.",
    "..OTO..",
    "..OCO..",
    ".OCTCO.",
    "OCTTTCO",
    "OCCCCCO",
    "OOOOOOO",
]

# Fuente bitmap 5 × 7 en mayúsculas. Las dos filas superiores de cada celda guardan los acentos.
GLYPHS = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "J": ["..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    ":": [".", "#", ".", ".", ".", "#", "."],
    ".": [".", ".", ".", ".", ".", ".", "#"],
    ",": ["..", "..", "..", "..", "..", ".#", "#."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "-": ["....", "....", "....", "####", "....", "....", "...."],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    "!": ["#", "#", "#", "#", "#", ".", "#"],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
}
ACCENTS = {"Á": "A", "É": "E", "Í": "I", "Ó": "O", "Ú": "U", "Ñ": "N"}


def grid_surface(rows: list[str], palette: dict[str, str]) -> pygame.Surface:
    width = max(len(r) for r in rows)
    surface = pygame.Surface((width, len(rows)), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        assert len(row) == width, f"fila {y} mide {len(row)} y no {width}: {row!r}"
        for x, key in enumerate(row):
            if key != ".":
                surface.set_at((x, y), palette[key])
    return surface


def explorer_frames() -> dict[str, pygame.Surface]:
    return {
        name: grid_surface(EXPLORER_BODY + EXPLORER_HEM[name] + EXPLORER_FEET[name], PALETTE)
        for name in EXPLORER_FEET
    }


def shadow_frames() -> list[pygame.Surface]:
    """Dos fotogramas: púas extendidas y púas recogidas, para que la sombra respire."""
    center = len(SHADOW) // 2
    rows = [list(row) for row in SHADOW]
    for y, row in enumerate(SHADOW):
        for x, key in enumerate(row):
            if key == "X":
                # La punta desaparece y el tallo, un píxel más cerca del centro, pasa a ser la punta.
                rows[y][x] = "."
                sx = x + (center > x) - (center < x)
                sy = y + (center > y) - (center < y)
                rows[sy][sx] = "X"
    retracted = ["".join(row) for row in rows]
    return [grid_surface(SHADOW, SHADOW_PALETTE), grid_surface(retracted, SHADOW_PALETTE)]


def sparkle_frames() -> pygame.Surface:
    """Destello de recolección en cuatro fotogramas de 15 × 15, en tira horizontal."""
    size = 15
    strip = pygame.Surface((size * 4, size), pygame.SRCALPHA)
    c = size // 2
    white, light, mid = pygame.Color("#ffffff"), pygame.Color("#b8fff2"), pygame.Color("#4cf4d3")
    for frame in range(4):
        ox = frame * size
        reach = 2 + frame * 2
        if frame < 2:  # cruz central brillante
            for d in range(-reach, reach + 1):
                strip.set_at((ox + c + d, c), white if abs(d) <= 1 else light)
                strip.set_at((ox + c, c + d), white if abs(d) <= 1 else light)
        for i in range(8):  # chispas que se abren y se apagan
            angle = math.pi * i / 4
            x = round(c + math.cos(angle) * (reach + 1))
            y = round(c + math.sin(angle) * (reach + 1))
            color = light if frame < 2 else mid
            if 0 <= x < size and 0 <= y < size:
                strip.set_at((ox + x, y), color)
                if frame == 1 and i % 2 == 0:
                    strip.set_at((ox + round(c + math.cos(angle) * reach), round(c + math.sin(angle) * reach)), white)
    return strip


def font_atlas() -> pygame.Surface:
    cell_w, cell_h = FONT_CELL
    atlas = pygame.Surface((cell_w * len(FONT_CHARS), cell_h), pygame.SRCALPHA)
    acute = {5: ["...#.", "..#.."], 3: ["..#", ".#."]}
    tilde = [".##.#", "#.##."]
    for index, char in enumerate(FONT_CHARS):
        base = ACCENTS.get(char, char)
        rows = GLYPHS[base]
        width = len(rows[0])
        top = tilde if char == "Ñ" else acute[width] if char in ACCENTS else ["." * width] * 2
        for y, row in enumerate(top + rows):
            for x, key in enumerate(row):
                if key == "#":
                    atlas.set_at((index * cell_w + x, y), "#ffffff")
    return atlas


def value_noise(rng: Random, width: int, height: int, cell: int) -> list[list[float]]:
    """Ruido suave: valores aleatorios en una rejilla gruesa e interpolación bilineal."""
    gw, gh = width // cell + 2, height // cell + 2
    grid = [[rng.random() for _ in range(gw)] for _ in range(gh)]
    field = []
    for y in range(height):
        gy, ty = divmod(y / cell, 1)
        gy = int(gy)
        row = []
        for x in range(width):
            gx, tx = divmod(x / cell, 1)
            gx = int(gx)
            top = grid[gy][gx] * (1 - tx) + grid[gy][gx + 1] * tx
            bottom = grid[gy + 1][gx] * (1 - tx) + grid[gy + 1][gx + 1] * tx
            row.append(top * (1 - ty) + bottom * ty)
        field.append(row)
    return field


BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def dither_pick(value: float, x: int, y: int, colors: list[str]) -> str:
    """Elige un color de la rampa con tramado ordenado para pasar de un tono a otro sin bandas."""
    scaled = value * (len(colors) - 1)
    low = int(scaled)
    frac = scaled - low
    threshold = (BAYER[y % 4][x % 4] + 0.5) / 16
    index = min(low + (1 if frac > threshold else 0), len(colors) - 1)
    return colors[index]


def arena_background(width: int, height: int, hud_rows: int) -> pygame.Surface:
    """Suelo de caverna con marcador de roca. Las texturas son tenues para no parecer obstáculos."""
    rng = Random(31)
    surface = pygame.Surface((width, height))
    ramp = ["#0b1430", "#0e1837", "#111d40", "#142248"]
    noise = value_noise(rng, width, height, 18)
    detail = value_noise(rng, width, height, 5)
    for y in range(hud_rows, height):
        for x in range(width):
            value = noise[y][x] * 0.75 + detail[y][x] * 0.25
            # Viñeta suave hacia los bordes. Sin llegar al negro para que las sombras se vean.
            edge = min(x, width - 1 - x, y - hud_rows, height - 1 - y)
            value -= max(0.0, (16 - edge) / 16) * 0.55
            surface.set_at((x, y), dither_pick(min(max(value, 0), 1), x, y, ramp))

    # Grietas: caminos aleatorios oscuros con un borde inferior apenas más claro.
    for _ in range(26):
        x, y = rng.randrange(width), rng.randrange(hud_rows + 4, height - 2)
        dx = rng.choice((-1, 1))
        for _ in range(rng.randrange(6, 18)):
            if hud_rows < y < height - 1 and 0 <= x < width:
                surface.set_at((x, y), "#08102a")
                surface.set_at((x, y + 1), "#17254d")
            x += dx
            y += rng.choice((-1, 0, 0, 1))

    # Guijarros pequeños con luz desde arriba.
    for _ in range(140):
        x, y = rng.randrange(2, width - 3), rng.randrange(hud_rows + 3, height - 3)
        w = rng.choice((1, 2, 2, 3))
        for i in range(w):
            surface.set_at((x + i, y), "#1a2953")
            surface.set_at((x + i, y + 1), "#090f27")
        surface.set_at((x, y - 1 if w > 2 else y), "#22355f")

    # Motas de liquen azul, muy discretas.
    for _ in range(70):
        x, y = rng.randrange(width), rng.randrange(hud_rows + 2, height)
        surface.set_at((x, y), "#1d3560")

    # Labio de roca bajo el marcador.
    for x in range(width):
        depth = 1 + (rng.random() < 0.35) + (rng.random() < 0.12)
        for d in range(depth):
            surface.set_at((x, hud_rows + d), "#070c20")

    # Marcador: losa de piedra oscura con un filo iluminado.
    hud = ["#0a0f25", "#0c122b"]
    hud_noise = value_noise(rng, width, hud_rows, 6)
    for y in range(hud_rows):
        for x in range(width):
            surface.set_at((x, y), dither_pick(hud_noise[y][x], x, y, hud))
    for x in range(width):
        surface.set_at((x, 0), "#1c2a52")
        surface.set_at((x, hud_rows - 2), "#2b3f6b")
        surface.set_at((x, hud_rows - 1), "#05081a")
    return surface


def title_background(width: int, height: int) -> pygame.Surface:
    """Interior de una caverna con estalactitas y vetas de cristal en los extremos."""
    rng = Random(7)
    surface = pygame.Surface((width, height))
    sky = ["#060a1c", "#0a1230", "#0f1a40", "#142450"]
    for y in range(height):
        value = 1 - abs(y - height * 0.55) / (height * 0.6)
        for x in range(width):
            glow = 1 - abs(x - width / 2) / (width * 0.75)
            surface.set_at((x, y), dither_pick(min(max(value * 0.7 + glow * 0.35, 0), 1), x, y, sky))

    def jagged(base: int, amplitude: int, step: int, seed: int) -> list[int]:
        local = Random(seed)
        points = []
        value = base
        for _ in range(0, width + step, step):
            value = base + local.randrange(-amplitude, amplitude + 1)
            points.append(value)
        line = []
        for x in range(width):
            i, t = divmod(x / step, 1)
            i = int(i)
            line.append(round(points[i] * (1 - t) + points[i + 1] * t))
        return line

    # Techo en dos capas con estalactitas.
    for color, base, amp, step, seed, spikes in (
        ("#16224a", 14, 5, 9, 1, 16),
        ("#0d1534", 8, 4, 7, 2, 11),
    ):
        ceiling = jagged(base, amp, step, seed)
        for x in range(width):
            for y in range(ceiling[x]):
                surface.set_at((x, y), color)
        for _ in range(spikes):
            x = rng.randrange(4, width - 4)
            length = rng.randrange(6, 24)
            half = rng.randrange(2, 4)
            top = ceiling[x]
            for y in range(length):
                w = round(half * (1 - y / length))
                for dx in range(-w, w + 1):
                    if 0 <= x + dx < width:
                        surface.set_at((x + dx, top + y), color)

    # Suelo en dos capas con estalagmitas.
    for color, base, amp, step, seed, spikes in (
        ("#111b3e", height - 26, 4, 10, 3, 9),
        ("#0a1230", height - 14, 3, 8, 4, 7),
    ):
        ground = jagged(base, amp, step, seed)
        for x in range(width):
            for y in range(ground[x], height):
                surface.set_at((x, y), color)
        for _ in range(spikes):
            x = rng.randrange(4, width - 4)
            length = rng.randrange(5, 16)
            half = rng.randrange(2, 4)
            for y in range(length):
                w = round(half * (1 - y / length))
                for dx in range(-w, w + 1):
                    if 0 <= x + dx < width:
                        surface.set_at((x + dx, ground[x] - y), color)

    # Vetas de cristal en las esquinas inferiores, con halo tramado.
    def halo(cx: int, cy: int, radius: int) -> None:
        for y in range(cy - radius, cy + radius + 1):
            for x in range(cx - radius, cx + radius + 1):
                if 0 <= x < width and 0 <= y < height:
                    d = math.hypot(x - cx, y - cy) / radius
                    if d < 1 and (BAYER[y % 4][x % 4] + 0.5) / 16 > d + 0.25:
                        base = pygame.Color(surface.get_at((x, y)))
                        surface.set_at((x, y), base.lerp("#1d6b7a", 0.45))

    def prism(x: int, ground_y: int, height_px: int, width_px: int) -> None:
        # Prisma vertical con punta, cara izquierda clara y derecha oscura.
        for y in range(height_px):
            tip = min(width_px, y + 1)
            for dx in range(-tip, tip + 1):
                color = "#9ff9ea" if dx < 0 else "#3fe0c5" if dx == 0 else "#1a9fa8"
                if dx == -tip or dx == tip:
                    color = "#0b3a46"
                surface.set_at((x + dx, ground_y - height_px + y), color)

    for cx, sizes in ((24, ((-10, 18, 3), (0, 28, 4), (9, 14, 3))), (width - 26, ((-8, 15, 3), (2, 24, 4), (11, 12, 2)))):
        ground_y = height - 15
        halo(cx, ground_y - 12, 30)
        for dx, h, w in sizes:
            prism(cx + dx, ground_y + 2, h, w)
            surface.set_at((cx + dx - 1, ground_y - h + w + 3), "#f0fffc")

    # Polvo flotante.
    for _ in range(45):
        x, y = rng.randrange(width), rng.randrange(20, height - 30)
        surface.set_at((x, y), rng.choice(("#3a5590", "#2a4070", "#5d7cb5")))
    return surface


def save(surface: pygame.Surface, name: str) -> None:
    pygame.image.save(surface, OUT / name)
    print(f"{name:24} {surface.get_width():4} × {surface.get_height()}")


def main() -> None:
    pygame.init()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, frame in explorer_frames().items():
        save(frame, f"explorador_{name}.png")
    for index, frame in enumerate(shadow_frames(), start=1):
        save(frame, f"sombra_{index}.png")
    save(grid_surface(CRYSTAL, CRYSTAL_PALETTE), "cristal.png")
    save(grid_surface(HOURGLASS, {"O": "#141a33", "C": "#c9d8f5", "T": "#e8c070"}), "reloj.png")
    save(sparkle_frames(), "destello.png")
    save(font_atlas(), "fuente_pixel.png")
    save(arena_background(480, 270, 20), "suelo_caverna.png")
    save(title_background(240, 135), "portada_fondo.png")
    pygame.quit()


if __name__ == "__main__":
    main()
