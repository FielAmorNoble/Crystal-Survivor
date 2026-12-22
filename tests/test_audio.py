"""Controles, transiciones, mezcla local y formato de los recursos de sonido."""

import os
import sys
import unittest
import wave
from array import array
from random import Random
from unittest.mock import Mock, patch

import pygame

from audio import Audio, SOUNDS
from game import GAME_OVER, PLAYING, Game
from main import handle_event


class RecordingTests(unittest.TestCase):
    def test_wav_format_duration_and_headroom(self):
        for name, duration in (("background", 32), ("collect", 0.34), ("gameover", 0.93)):
            with self.subTest(track=name), wave.open(str(SOUNDS / f"{name}.wav")) as wav:
                self.assertEqual((wav.getnchannels(), wav.getsampwidth(), wav.getframerate()), (2, 2, 44100))
                self.assertEqual(wav.getnframes(), round(duration * 44100))
                samples = array("h", wav.readframes(wav.getnframes()))
                if sys.byteorder != "little":
                    samples.byteswap()
                self.assertTrue(10000 < max(map(abs, samples)) < 30000)
                for channel in (0, 1):
                    self.assertLess(abs(samples[channel] - samples[channel-2]), 256)

    def test_real_mixer_with_virtual_device(self):
        with patch.dict(os.environ, SDL_AUDIODRIVER="dummy"):
            self.addCleanup(pygame.mixer.quit)
            audio = Audio()
            self.assertTrue(audio.available)
            track = audio.music.get_sound()
            self.assertAlmostEqual(track.get_length(), 32)
            for sound, previous in [(track, 0.32), (audio.collect, 0.56), (audio.defeat, 0.53)]:
                self.assertAlmostEqual(sound.get_volume(), previous * 0.70, delta=1/128)
            self.assertLess(track.get_volume(), audio.collect.get_volume())
            self.assertLess(track.get_volume(), audio.defeat.get_volume())
            audio.collect.play()
            audio.toggle()
            audio.toggle()
            self.assertEqual(audio.collect.get_num_channels(), 0)
            self.assertIs(audio.music.get_sound(), track)
            self.assertEqual(track.get_num_channels(), 1)

    def test_missing_device_logs_once_and_game_still_runs(self):
        game = Game(Random(2))
        with patch("pygame.mixer.init", side_effect=pygame.error("sin dispositivo")), self.assertLogs(level="WARNING") as log:
            audio = Audio()
            game.start()
            audio.toggle()
            game.update(0.02, (1, 0))
            audio.on_update(game, PLAYING, 0)
            self.assertEqual(audio.label, "SIN AUDIO")
            self.assertEqual(game.phase, PLAYING)
        self.assertEqual(len(log.output), 1)
        self.assertIn("sin dispositivo", log.output[0])


class SoundEventTests(unittest.TestCase):
    def setUp(self):
        self.mixer = self.enterContext(patch("audio.pygame.mixer"))
        self.tracks = {name: Mock() for name in ("background", "collect", "gameover")}
        self.mixer.Sound.side_effect = lambda path: self.tracks[path.stem]
        self.audio = Audio()
        self.game = Game(Random(42))

    def key(self, key):
        handle_event(self.game, pygame.event.Event(pygame.KEYDOWN, key=key), self.audio)

    def frame(self, key=None):
        phase, score = self.game.phase, self.game.score
        if key is not None:
            self.key(key)
        self.game.update(0.016, (0, 0))
        self.audio.on_update(self.game, phase, score)

    def touch(self, body):
        body.x, body.y = self.game.player.x, self.game.player.y

    def test_one_effect_per_crystal(self):
        self.frame(pygame.K_RETURN)
        for crystal in self.game.crystals[:2]:
            self.touch(crystal)
        self.frame()
        self.frame()
        self.assertEqual(self.game.score, 20)
        self.assertEqual(self.audio.collect.play.call_count, 2)

    def test_pause_respects_mute_and_never_restarts_the_theme(self):
        self.frame(pygame.K_RETURN)
        self.frame(pygame.K_ESCAPE)
        self.audio.music.pause.assert_called_once()
        self.frame(pygame.K_m)
        self.frame(pygame.K_ESCAPE)
        self.audio.music.unpause.assert_not_called()
        self.frame(pygame.K_ESCAPE)
        self.frame(pygame.K_m)
        self.audio.music.unpause.assert_not_called()
        self.frame(pygame.K_ESCAPE)
        self.audio.music.unpause.assert_called_once()
        self.audio.music.play.assert_called_once()

    def test_three_restarts_and_defeat_overrides_pickup(self):
        self.frame(pygame.K_RETURN)
        for i in range(3):
            self.touch(self.game.crystals[0])
            self.touch(self.game.enemies[0])
            self.frame()
            self.frame()
            self.assertEqual(self.game.phase, GAME_OVER)
            self.assertEqual(self.audio.defeat.play.call_count, i + 1)
            self.frame(pygame.K_r)
            self.assertEqual(self.game.phase, PLAYING)
        self.audio.collect.play.assert_not_called()
        self.assertEqual(self.audio.defeat.stop.call_count, 3)
        self.audio.music.play.assert_called_once_with(self.tracks["background"], loops=-1)

    def test_mute_survives_restart_without_replaying_events(self):
        self.key(pygame.K_m)
        self.frame(pygame.K_RETURN)
        self.touch(self.game.crystals[0])
        self.frame()
        self.touch(self.game.enemies[0])
        self.frame()
        self.assertEqual(self.game.phase, GAME_OVER)
        self.key(pygame.K_m)
        self.assertFalse(self.audio.muted)
        self.key(pygame.K_m)
        self.frame(pygame.K_r)
        self.assertTrue(self.audio.muted)
        self.key(pygame.K_m)
        self.frame()
        self.assertEqual(self.audio.music.unpause.call_count, 2)
        self.audio.collect.play.assert_not_called()
        self.audio.defeat.play.assert_not_called()
        self.touch(self.game.crystals[0])
        self.frame()
        self.audio.collect.play.assert_called_once()
