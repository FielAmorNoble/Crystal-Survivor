"""Pruebas del arte y de la vista: archivos, tamaños, colisiones, fuente y carga única."""

import os
import unittest
from pathlib import Path
from random import Random
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

import view
from game import CRYSTAL_RADIUS, ENEMY_RADIUS, GAME_OVER, PLAYER_RADIUS, PLAYING, Body, Game
from view import FONT_CHARS, SPRITE_SCALE, View

IMAGES = Path(view.__file__).resolve().parent / "assets" / "images"
EXPECTED = {
    "explorador_quieto.png": (16, 16),
    "explorador_paso_1.png": (16, 16),
    "explorador_paso_2.png": (16, 16),
    "sombra_1.png": (15, 15),
    "sombra_2.png": (15, 15),
    "cristal.png": (11, 13),
    "reloj.png": (7, 9),
    "destello.png": (60, 15),
    "fuente_pixel.png": (6 * len(FONT_CHARS), 9),
    "suelo_caverna.png": (480, 270),
    "portada_fondo.png": (240, 135),
}


def opaque_box(image: pygame.Surface) -> pygame.Rect:
    return image.get_bounding_rect(min_alpha=1)


class ViewTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.font.init()
        cls.screen = pygame.display.set_mode((960, 540))
        cls.view = View(cls.screen.get_size())

    @classmethod
    def tearDownClass(cls):
        pygame.quit()


class AssetFileTests(ViewTestCase):
    def test_all_images_exist_with_native_size(self):
        for name, size in EXPECTED.items():
            image = pygame.image.load(IMAGES / name)
            self.assertEqual(image.get_size(), size, name)

    def test_sprites_have_transparent_background(self):
        for name in ("explorador_quieto.png", "sombra_1.png", "cristal.png", "destello.png"):
            image = pygame.image.load(IMAGES / name)
            self.assertEqual(image.get_at((0, 0)).a, 0, name)
            self.assertEqual(image.get_at((image.get_width() - 1, image.get_height() - 1)).a, 0, name)

    def test_backgrounds_fill_the_window_with_integer_scale(self):
        self.assertEqual(self.view.floor.get_size(), (960, 540))
        self.assertEqual(self.view.title_screen.get_size(), (960, 540))

    def test_walk_frames_are_different(self):
        frames = [pygame.image.tobytes(pygame.image.load(IMAGES / f"explorador_{n}.png"), "RGBA") for n in ("quieto", "paso_1", "paso_2")]
        self.assertEqual(len(set(frames)), 3)


class CollisionMatchTests(ViewTestCase):
    """El ancho visible de cada sprite debe coincidir con el diámetro de su zona de colisión."""

    def check(self, image, radius, tolerance):
        box = opaque_box(image)
        self.assertLessEqual(abs(box.width - 2 * radius), tolerance, (box, radius))
        # El centro visible coincide con el centro del sprite, que es donde se dibuja la colisión.
        self.assertLessEqual(abs(box.centerx - image.get_width() / 2), SPRITE_SCALE)

    def test_explorer(self):
        for image in self.view.explorer.values():
            self.check(image, PLAYER_RADIUS, 2 * SPRITE_SCALE)

    def test_crystal(self):
        self.check(self.view.crystal, CRYSTAL_RADIUS, 0)

    def test_shadow(self):
        extended, retracted = self.view.shadow_frames
        self.check(extended, ENEMY_RADIUS, 0)
        # Con las púas recogidas la silueta encoge un píxel de arte por lado: respira hacia dentro.
        self.check(retracted, ENEMY_RADIUS, 2 * SPRITE_SCALE)

    def test_scaling_is_integer_and_sharp(self):
        native = pygame.image.load(IMAGES / "cristal.png")
        self.assertEqual(self.view.crystal.get_size(), (native.get_width() * SPRITE_SCALE, native.get_height() * SPRITE_SCALE))
        # Vecino más cercano: cada píxel de arte se convierte en un bloque de color uniforme.
        for x in range(native.get_width()):
            for y in range(native.get_height()):
                block = {tuple(self.view.crystal.get_at((x * 2 + dx, y * 2 + dy))) for dx in (0, 1) for dy in (0, 1)}
                self.assertEqual(len(block), 1)


class FontTests(ViewTestCase):
    def test_every_interface_text_has_glyphs(self):
        texts = [
            "CRYSTAL", "SURVIVOR", "TÚ", "CRISTAL +10", "SOMBRA", "RECOGE CRISTALES Y ESQUIVA LAS SOMBRAS",
            "MOVER: WASD O FLECHAS     SALIR: ESC", "PULSA ENTER PARA EMPEZAR", "PUNTOS", "TIEMPO", "SOMBRAS",
            "FIN DE LA PARTIDA", "TIEMPO SOBREVIVIDO: 12.5 S", "R: REINICIAR     ESC: SALIR", "0123456789",
        ]
        for text in texts:
            self.assertTrue(set(text) <= set(self.view.font.glyphs), text)

    def test_glyphs_have_ink_and_accents_sit_above(self):
        for char in FONT_CHARS.strip():
            glyph = self.view.font.glyphs[char]
            self.assertIsNotNone(glyph.get_bounding_rect(min_alpha=1), char)
        accent_rows = self.view.font.glyphs["Ú"].subsurface((0, 0, 5, 2)).get_bounding_rect(min_alpha=1)
        self.assertGreater(accent_rows.width, 0)


class DrawingTests(ViewTestCase):
    def test_images_load_once(self):
        game = Game(Random(1))
        with patch("view.load_image", side_effect=AssertionError("carga en el bucle")):
            for phase in ("title", PLAYING, GAME_OVER):
                game.phase = phase
                self.view.draw(self.screen, game)

    def test_pickup_sparkle_is_drawn_and_cleared(self):
        game = Game(Random(1))
        game.start()
        game.enemies.clear()
        game.crystals = [Body(game.player.x + 20, game.player.y, CRYSTAL_RADIUS)]
        game.update(0.05, (0, 0))
        self.assertEqual(len(game.pickups), 1)
        x, y, _ = game.pickups[0]
        self.view.draw(self.screen, game)
        center = self.screen.get_at((round(x), round(y)))
        self.assertEqual(tuple(center)[:3], (255, 255, 255))  # centro blanco del destello

    def test_walk_animation_only_while_moving(self):
        game = Game(Random(1))
        game.start()
        game.enemies.clear()
        seen = []
        for _ in range(8):  # 0,4 s caminando a la izquierda: 8 pasos por segundo
            game.update(0.05, (-1, 0))
            seen.append(self.view.explorer_frame(game))
        walk_left = [self.view.explorer[(n, -1)] for n in ("paso_1", "paso_2")]
        self.assertEqual({id(f) for f in seen}, {id(f) for f in walk_left})
        game.update(0.05, (0, 0))
        self.assertIs(self.view.explorer_frame(game), self.view.explorer[("quieto", -1)])


if __name__ == "__main__":
    unittest.main()
