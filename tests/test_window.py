"""Pruebas de la ventana sin depender del escritorio ni del audio."""

import os
import unittest
from collections import defaultdict
from random import Random
from unittest.mock import patch

import pygame

import main
from game import GAME_OVER, PAUSED, PLAYING, TITLE, Game


class WindowTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SDL_AUDIODRIVER="dummy"))

    def check_exit(self, event):
        # El primer ciclo dibuja la portada. El segundo entrega la orden de salida.
        with (
            patch.dict(os.environ, SDL_VIDEODRIVER="dummy"),
            patch("pygame.event.get", side_effect=[[], [event]]),
            patch("pygame.display.flip", wraps=pygame.display.flip) as flip,
            patch("pygame.display.set_mode", wraps=pygame.display.set_mode) as open_window,
        ):
            main.main()
            open_window.assert_called_once_with((960, 540))
            flip.assert_called_once()
        self.assertFalse(pygame.display.get_init())
        self.assertFalse(pygame.font.get_init())

    def test_escape(self):
        self.check_exit(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE))

    def test_close_button(self):
        self.check_exit(pygame.event.Event(pygame.QUIT))

    def test_full_cycle_in_window(self):
        # Dos pausas en la misma sesión, una para reanudar y otra para salir.
        games = []

        def capture_game(*args, **kwargs):
            games.append(Game(*args, **kwargs))
            return games[-1]

        def lose(*_):
            match = games[0]
            match.enemies[0].x, match.enemies[0].y = match.player.x, match.player.y
            return []

        key = lambda k: pygame.event.Event(pygame.KEYDOWN, key=k)
        frames = [[], [key(pygame.K_RETURN)], [key(pygame.K_ESCAPE)], [], [key(pygame.K_ESCAPE)],
                  lose, [], [key(pygame.K_r)], [], [key(pygame.K_ESCAPE)], [key(pygame.K_q)]]
        phases = []
        def next_events():
            frame = frames.pop(0)
            return frame() if callable(frame) else frame

        with (
            patch.dict(os.environ, SDL_VIDEODRIVER="dummy"),
            patch("main.Game", side_effect=capture_game),
            patch("pygame.time.Clock") as clock,  # 16 ms por fotograma, sin depender del equipo
            patch("pygame.event.get", side_effect=next_events),
            patch("pygame.display.flip", side_effect=lambda: phases.append(games[0].phase)),
        ):
            clock.return_value.tick.return_value = 16
            main.main()
        self.assertEqual(phases, [TITLE, PLAYING, PAUSED, PAUSED, PLAYING, GAME_OVER, GAME_OVER, PLAYING, PLAYING, PAUSED])
        self.assertEqual(games[0].score, 0)
        self.assertFalse(pygame.display.get_init())


class InputTests(unittest.TestCase):
    def pressed(self, *keys):
        state = defaultdict(bool)
        for k in keys:
            state[k] = True
        return state

    def test_wasd_and_arrows(self):
        self.assertEqual(main.read_direction(self.pressed()), (0, 0))
        self.assertEqual(main.read_direction(self.pressed(pygame.K_d)), (1, 0))
        self.assertEqual(main.read_direction(self.pressed(pygame.K_LEFT)), (-1, 0))
        self.assertEqual(main.read_direction(self.pressed(pygame.K_w, pygame.K_RIGHT)), (1, -1))
        self.assertEqual(main.read_direction(self.pressed(pygame.K_DOWN, pygame.K_a)), (-1, 1))

    def test_both_schemes_together_do_not_double_speed(self):
        self.assertEqual(main.read_direction(self.pressed(pygame.K_d, pygame.K_RIGHT)), (1, 0))
        self.assertEqual(main.read_direction(self.pressed(pygame.K_a, pygame.K_d)), (0, 0))

    def test_keys_change_screens(self):
        match = Game(Random(3))
        key = lambda k: pygame.event.Event(pygame.KEYDOWN, key=k)
        self.assertTrue(main.handle_event(match, key(pygame.K_r)))
        self.assertEqual(match.phase, TITLE)
        self.assertTrue(main.handle_event(match, key(pygame.K_KP_ENTER)))
        self.assertEqual(match.phase, PLAYING)
        match.phase = GAME_OVER
        self.assertFalse(main.handle_event(match, key(pygame.K_ESCAPE)))
        main.handle_event(match, key(pygame.K_RETURN))
        self.assertEqual(match.phase, GAME_OVER)
        main.handle_event(match, key(pygame.K_r))
        self.assertEqual(match.phase, PLAYING)
        self.assertTrue(main.handle_event(match, key(pygame.K_q)))
        self.assertTrue(main.handle_event(match, key(pygame.K_ESCAPE)))
        self.assertEqual(match.phase, PAUSED)
        self.assertFalse(main.handle_event(match, pygame.event.Event(pygame.QUIT)))

    def test_pause_freezes_world_then_continues_at_next_spawn(self):
        match = Game(Random(7))
        match.start()
        match.elapsed = 14.99
        match.score = 20
        match.pickups.append((150, 160, 14.8))
        def snapshot():
            return (match.elapsed, match.score, match.walk_time, tuple(match.pickups),
                    [(b.x, b.y) for b in [match.player, *match.enemies, *match.crystals]])
        original = snapshot()
        match.toggle_pause()
        self.assertFalse(match.restart())
        self.assertFalse(match.start())
        for _ in range(1200):
            match.update(0.016, (1, 1))
        self.assertEqual(snapshot(), original)
        match.toggle_pause()
        match.update(0.016, (1, 1))
        self.assertAlmostEqual(match.elapsed, 15.006)
        self.assertEqual(len(match.enemies), 3)


if __name__ == "__main__":
    unittest.main()
