"""Dibujo de Crystal Survivor con el pixel art de assets/images/.

Las imágenes se cargan y se escalan una sola vez, por múltiplos enteros y sin suavizado.
La vista solo lee el estado de la partida: no cambia ninguna regla.
"""

from __future__ import annotations

import math
from pathlib import Path

import pygame

from game import FIELD, GAME_OVER, HUD_HEIGHT, PAUSED, PICKUP_MEMORY, TITLE, Game

IMAGES = Path(__file__).resolve().parent / "assets" / "images"

SPRITE_SCALE = 2  # un píxel de arte ocupa 2 × 2 píxeles de pantalla
LEGEND_SCALE = 3  # la leyenda de la portada usa los mismos sprites, algo más grandes
WALK_FPS = 8  # cambios de pie por segundo al caminar
SPARKLE_FRAME = 0.1  # duración de cada fotograma del destello

# Fuente bitmap propia. Cada celda mide 6 × 9: dos filas de acento y siete de letra.
FONT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789ÁÉÍÓÚÑ:.,+-/!? "
FONT_CELL = (6, 9)
CAPS_CENTER = 5.5  # fila central de las mayúsculas dentro de la celda

# Paleta de la interfaz.
INK = "#070b1e"
TEXT = "#f3fcff"
TEXT_SOFT = "#b9c9ec"
IVORY = "#f3ecd9"
CRYSTAL = "#4cf4d3"
CRYSTAL_DEEP = "#1a9fa8"
CORAL = "#ff6f61"
CORAL_DEEP = "#c2415a"
PANEL = (7, 11, 30, 225)
PANEL_EDGE = "#2b3f6b"


def load_image(name: str) -> pygame.Surface:
    image = pygame.image.load(IMAGES / name)
    return image.convert_alpha() if pygame.display.get_surface() else image


def upscale(image: pygame.Surface, factor: int) -> pygame.Surface:
    """Escala por vecino más cercano: cada píxel de arte se convierte en un bloque nítido."""
    return pygame.transform.scale_by(image, factor)


class PixelFont:
    def __init__(self, atlas: pygame.Surface) -> None:
        cell_w, cell_h = FONT_CELL
        self.glyphs: dict[str, pygame.Surface] = {}
        for index, char in enumerate(FONT_CHARS):
            glyph = atlas.subsurface((index * cell_w, 0, cell_w, cell_h))
            used = [x for x in range(cell_w) for y in range(cell_h) if glyph.get_at((x, y)).a]
            width = max(used) + 1 if used else 3
            self.glyphs[char] = glyph.subsurface((0, 0, width, cell_h)).copy()
        self.cache: dict[tuple, pygame.Surface] = {}

    def render(self, text: str, scale: int, color, shadow=INK, gradient=None) -> pygame.Surface:
        """Texto en mayúsculas. Con shadow añade un contorno oscuro de un píxel de arte."""
        key = (text, scale, str(color), str(shadow), str(gradient))
        if key in self.cache:
            return self.cache[key]
        chars = [self.glyphs.get(c, self.glyphs["?"]) for c in text.upper()]
        width = sum(g.get_width() for g in chars) + max(len(chars) - 1, 0)
        ink = pygame.Surface((max(width, 1), FONT_CELL[1]), pygame.SRCALPHA)
        x = 0
        for glyph in chars:
            ink.blit(glyph, (x, 0))
            x += glyph.get_width() + 1
        fill = ink.copy()
        fill.fill(pygame.Color(color), special_flags=pygame.BLEND_RGBA_MULT)
        if gradient:  # las tres filas superiores de la letra en un tono más claro
            fill.fill(pygame.Color(gradient), (0, 2, width, 3), special_flags=pygame.BLEND_RGBA_MULT)
            top = ink.subsurface((0, 2, max(width, 1), 3)).copy()
            top.fill(pygame.Color(gradient), special_flags=pygame.BLEND_RGBA_MULT)
            fill.blit(top, (0, 2))
        if shadow:
            out = pygame.Surface((width + 2, FONT_CELL[1] + 3), pygame.SRCALPHA)
            dark = ink.copy()
            dark.fill(pygame.Color(shadow), special_flags=pygame.BLEND_RGBA_MULT)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, 1), (1, 1), (0, 2), (-1, -1), (1, -1)):
                out.blit(dark, (1 + dx, 1 + dy))
            out.blit(fill, (1, 1))
            fill = out
        image = upscale(fill, scale)
        if len(self.cache) > 300:
            self.cache.clear()
        self.cache[key] = image
        return image

    def draw(self, surface, text, scale, color, pos, align="center", **style) -> pygame.Rect:
        """Dibuja alineando por el centro vertical de las mayúsculas en pos."""
        image = self.render(text, scale, color, **style)
        # El contorno añade un píxel de arte alrededor: se descuenta para alinear la letra.
        border = scale if style.get("shadow", INK) else 0
        x, y = pos
        rect = image.get_rect(top=round(y - CAPS_CENTER * scale) - border)
        if align == "left":
            rect.left = x - border
        elif align == "right":
            rect.right = x + border
        else:
            rect.centerx = x
        surface.blit(image, rect)
        return rect


def pixel_disc(radius: int, color, alpha: int, dither: bool) -> pygame.Surface:
    """Disco a baja resolución. Con dither se desvanece hacia el borde con un tramado ordenado."""
    bayer = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]
    size = radius * 2 + 1
    disc = pygame.Surface((size, size), pygame.SRCALPHA)
    base = pygame.Color(color)
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - radius, y - radius) / (radius + 0.5)
            if d < 1 and (not dither or (bayer[y % 4][x % 4] + 0.5) / 16 > d * 0.95):
                disc.set_at((x, y), (base.r, base.g, base.b, alpha))
    return disc


def pixel_ellipse(width: int, height: int, alpha: int) -> pygame.Surface:
    ellipse = pygame.Surface((width, height), pygame.SRCALPHA)
    pygame.draw.ellipse(ellipse, (3, 5, 16, alpha), ellipse.get_rect())
    return ellipse


def pixel_panel(surface: pygame.Surface, rect: pygame.Rect, edge, fill=PANEL) -> None:
    """Panel con esquinas recortadas, como un marco de pixel art de dos píxeles."""
    s = SPRITE_SCALE
    body = pygame.Surface(rect.size, pygame.SRCALPHA)
    body.fill(fill)
    for corner in ((0, 0), (rect.w - s, 0), (0, rect.h - s), (rect.w - s, rect.h - s)):
        body.fill((0, 0, 0, 0), (*corner, s, s))
    surface.blit(body, rect)
    edge = pygame.Color(edge)
    pygame.draw.rect(surface, edge, (rect.left + s, rect.top, rect.w - 2 * s, s))
    pygame.draw.rect(surface, edge, (rect.left + s, rect.bottom - s, rect.w - 2 * s, s))
    pygame.draw.rect(surface, edge, (rect.left, rect.top + s, s, rect.h - 2 * s))
    pygame.draw.rect(surface, edge, (rect.right - s, rect.top + s, s, rect.h - 2 * s))


class View:
    def __init__(self, size: tuple[int, int]) -> None:
        self.size = size
        s = SPRITE_SCALE
        self.font = PixelFont(load_image("fuente_pixel.png"))

        walk = {name: load_image(f"explorador_{name}.png") for name in ("quieto", "paso_1", "paso_2")}
        self.art = {"explorer": walk["quieto"], "shadow": load_image("sombra_1.png"), "crystal": load_image("cristal.png")}
        self.explorer = {
            (name, facing): upscale(pygame.transform.flip(image, facing < 0, False), s)
            for name, image in walk.items()
            for facing in (1, -1)
        }
        self.shadow_frames = [upscale(load_image(f"sombra_{i}.png"), s) for i in (1, 2)]
        self.crystal = upscale(load_image("cristal.png"), s)
        strip = load_image("destello.png")
        cell = strip.get_height()
        self.sparkle = [upscale(strip.subsurface((i * cell, 0, cell, cell)), s) for i in range(strip.get_width() // cell)]
        self.hourglass = upscale(load_image("reloj.png"), 3)
        self.floor = upscale(load_image("suelo_caverna.png"), s)

        self.glow = upscale(pixel_disc(11, "#3fe0c5", 95, dither=True), s)
        self.aura = upscale(pixel_disc(12, "#ff6f61", 80, dither=True), s)  # halo de amenaza
        self.light = upscale(pixel_disc(34, "#a9c2ff", 26, dither=True), s)  # luz tenue del explorador
        self.ground = {
            "player": upscale(pixel_ellipse(12, 4, 120), s),
            "enemy": upscale(pixel_ellipse(13, 4, 140), s),
            "crystal": upscale(pixel_ellipse(8, 3, 90), s),
        }
        self.title_screen = self.build_title()

    # Portada ---------------------------------------------------------------------------------
    def build_title(self) -> pygame.Surface:
        screen = upscale(load_image("portada_fondo.png"), 4)
        center = self.size[0] // 2
        self.font.draw(screen, "CRYSTAL", 8, IVORY, (center, 84), gradient="#ffffff")
        self.font.draw(screen, "SURVIVOR", 8, CRYSTAL, (center, 160), gradient="#b8fff2")

        panel = pygame.Rect(0, 0, 700, 250)
        panel.center = (center, 352)
        pixel_panel(screen, panel, PANEL_EDGE)

        # Leyenda con los mismos sprites de la partida: qué eres, qué recoger y qué esquivar.
        legend_y = panel.top + 52
        items = (
            (self.art["explorer"], "TÚ", IVORY),
            (self.art["crystal"], "CRISTAL +10", CRYSTAL),
            (self.art["shadow"], "SOMBRA", CORAL),
        )
        widths = [self.font.render(text, 3, color).get_width() for _, text, color in items]
        gap, sprite_room = 44, 50
        total = sum(sprite_room + 10 + w for w in widths) + gap * (len(items) - 1)
        x = center - total // 2
        for (image, text, color), width in zip(items, widths):
            big = upscale(image, LEGEND_SCALE)
            screen.blit(big, big.get_rect(center=(x + sprite_room // 2, legend_y)))
            self.font.draw(screen, text, 3, color, (x + sprite_room + 10, legend_y), align="left")
            x += sprite_room + 10 + width + gap

        self.font.draw(screen, "RECOGE CRISTALES Y ESQUIVA LAS SOMBRAS", 3, TEXT, (center, panel.top + 122))
        self.font.draw(screen, "MOVER: WASD O FLECHAS     SALIR: ESC", 3, TEXT_SOFT, (center, panel.top + 170))
        return screen

    # Dibujo por fotograma --------------------------------------------------------------------
    def draw(self, screen: pygame.Surface, game: Game, audio_label: str = "") -> None:
        if game.phase == TITLE:
            screen.blit(self.title_screen, (0, 0))
            # Aviso intermitente: visible dos tercios de cada ciclo.
            if pygame.time.get_ticks() % 1200 < 800:
                self.font.draw(screen, "PULSA ENTER PARA EMPEZAR", 3, CRYSTAL, (self.size[0] // 2, 448))
            if audio_label:
                self.font.draw(screen, audio_label, 2, TEXT_SOFT, (self.size[0] // 2, 505))
            return
        self.draw_arena(screen, game)
        self.draw_hud(screen, game)
        if audio_label:
            self.font.draw(screen, audio_label, 2, TEXT_SOFT, (674, HUD_HEIGHT // 2 - 1))
        if game.phase == PAUSED:
            self.draw_pause(screen)
        elif game.phase == GAME_OVER:
            self.draw_game_over(screen, game)
        elif audio_label:
            self.font.draw(screen, "ESC: PAUSA", 2, TEXT_SOFT, (277, HUD_HEIGHT // 2 - 1))

    def blit_centered(self, screen, image, x, y) -> None:
        screen.blit(image, image.get_rect(center=(round(x), round(y))))

    def draw_arena(self, screen: pygame.Surface, game: Game) -> None:
        screen.blit(self.floor, (0, 0))
        t = game.elapsed

        for crystal in game.crystals:
            phase = crystal.x * 0.05
            self.glow.set_alpha(150 + round(70 * math.sin(t * 3 + phase)))
            self.blit_centered(screen, self.glow, crystal.x, crystal.y)
            self.blit_centered(screen, self.ground["crystal"], crystal.x, crystal.y + crystal.radius + 3)
        for crystal in game.crystals:
            bob = SPRITE_SCALE if math.sin(t * 2.5 + crystal.x * 0.05) > 0.3 else 0
            self.blit_centered(screen, self.crystal, crystal.x, crystal.y - bob)

        self.blit_centered(screen, self.light, game.player.x, game.player.y)
        for enemy in game.enemies:
            self.blit_centered(screen, self.aura, enemy.x, enemy.y)

        # Personaje y sombras ordenados por altura para que se superpongan con naturalidad.
        bodies = [(game.player.y, "player", game.player)] + [(e.y, "enemy", e) for e in game.enemies]
        for _, kind, body in sorted(bodies, key=lambda item: item[0]):
            self.blit_centered(screen, self.ground[kind], body.x, body.y + body.radius - 1)
            if kind == "player":
                self.blit_centered(screen, self.explorer_frame(game), body.x, body.y)
            else:
                index = game.enemies.index(body)
                frame = int(t * 3 + index * 0.37) % 2
                self.blit_centered(screen, self.shadow_frames[frame], body.x, body.y)

        for x, y, when in game.pickups:
            age = t - when
            frame = int(age / SPARKLE_FRAME)
            if frame < len(self.sparkle):
                self.blit_centered(screen, self.sparkle[frame], x, y)
            points = self.font.render("+10", 2, CRYSTAL).copy()
            points.set_alpha(round(255 * max(0.0, 1 - age / PICKUP_MEMORY)))
            screen.blit(points, points.get_rect(center=(round(x), round(y - 26 - age * 50))))

    def explorer_frame(self, game: Game) -> pygame.Surface:
        """Fotograma del explorador: alterna los dos pasos solo mientras se mueve."""
        step = ("paso_1", "paso_2")[int(game.walk_time * WALK_FPS) % 2] if game.moving else "quieto"
        return self.explorer[(step, game.facing)]

    def draw_hud(self, screen: pygame.Surface, game: Game) -> None:
        middle = HUD_HEIGHT // 2 - 1
        # Puntos a la izquierda, tiempo en el centro y sombras activas a la derecha.
        self.blit_centered(screen, self.crystal, 26, middle)
        rect = self.font.draw(screen, "PUNTOS", 2, TEXT_SOFT, (46, middle), align="left")
        self.font.draw(screen, str(game.score), 3, CRYSTAL, (rect.right + 8, middle), align="left")

        time_text = self.font.render(f"{game.elapsed:.1f} S", 3, TEXT)
        label = self.font.render("TIEMPO", 2, TEXT_SOFT)
        width = self.hourglass.get_width() + 8 + label.get_width() + 8 + time_text.get_width()
        x = self.size[0] // 2 - width // 2
        self.blit_centered(screen, self.hourglass, x + self.hourglass.get_width() // 2, middle)
        x += self.hourglass.get_width() + 8
        rect = self.font.draw(screen, "TIEMPO", 2, TEXT_SOFT, (x, middle), align="left")
        self.font.draw(screen, f"{game.elapsed:.1f} S", 3, TEXT, (rect.right + 8, middle), align="left")

        rect = self.font.draw(screen, str(len(game.enemies)), 3, CORAL, (self.size[0] - 18, middle), align="right")
        rect = self.font.draw(screen, "SOMBRAS", 2, TEXT_SOFT, (rect.left - 8, middle), align="right")
        self.blit_centered(screen, self.shadow_frames[0], rect.left - 22, middle)

    def shade_arena(self, screen: pygame.Surface) -> None:
        left, top, right, bottom = FIELD
        shade = pygame.Surface((right - left, bottom - top), pygame.SRCALPHA)
        shade.fill((4, 6, 18, 150))
        screen.blit(shade, (left, top))

    def draw_pause(self, screen: pygame.Surface) -> None:
        self.shade_arena(screen)
        x, y = self.size[0] // 2, (HUD_HEIGHT + self.size[1]) // 2
        panel = pygame.Rect(0, 0, 440, 204)
        panel.center = (x, y)
        pixel_panel(screen, panel, CRYSTAL_DEEP)
        for dx in (-110, 110):
            self.blit_centered(screen, self.crystal, x + dx, y - 48)
        self.font.draw(screen, "PAUSA", 6, CRYSTAL, (x, y - 48), gradient="#b8fff2")
        self.font.draw(screen, "ESC: REANUDAR", 3, TEXT, (x, y + 18))
        self.font.draw(screen, "Q: SALIR DEL JUEGO", 2, TEXT_SOFT, (x, y + 62))

    def draw_game_over(self, screen: pygame.Surface, game: Game) -> None:
        self.shade_arena(screen)
        _, top, _, bottom = FIELD
        center = self.size[0] // 2
        panel = pygame.Rect(0, 0, 600, 260)
        panel.center = (center, (top + bottom) // 2)
        pixel_panel(screen, panel, CORAL_DEEP)
        self.font.draw(screen, "FIN DE LA PARTIDA", 5, CORAL, (center, panel.top + 52))
        self.font.draw(screen, f"PUNTOS: {game.score}", 4, CRYSTAL, (center, panel.top + 116))
        self.font.draw(screen, f"TIEMPO SOBREVIVIDO: {game.elapsed:.1f} S", 3, TEXT, (center, panel.top + 168))
        self.font.draw(screen, "R: REINICIAR     ESC: SALIR", 3, TEXT_SOFT, (center, panel.top + 218))
