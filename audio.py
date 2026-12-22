"""Música y efectos locales. El juego puede continuar sin mezclador."""

import logging
from pathlib import Path

import pygame

from game import CRYSTAL_POINTS, GAME_OVER, PAUSED, PLAYING, Game

SOUNDS = Path(__file__).resolve().parent / "assets" / "audio"
MASTER_VOLUME = 0.70


class Audio:
    def __init__(self):
        self.available = False
        self.muted = False
        self.paused = False
        try:
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            # El canal reservado evita que un efecto interrumpa el bucle.
            pygame.mixer.set_reserved(1)
            self.music = pygame.mixer.Channel(0)
            theme = pygame.mixer.Sound(SOUNDS / "background.wav")
            self.collect = pygame.mixer.Sound(SOUNDS / "collect.wav")
            self.defeat = pygame.mixer.Sound(SOUNDS / "gameover.wav")
            theme.set_volume(0.32 * MASTER_VOLUME)
            self.collect.set_volume(0.56 * MASTER_VOLUME)
            self.defeat.set_volume(0.53 * MASTER_VOLUME)
            self.music.play(theme, loops=-1)
            self.available = True
        except (pygame.error, OSError) as error:
            self._disable(error)

    def _disable(self, error):
        self.available = False
        pygame.mixer.quit()
        logging.warning("Audio desactivado. El juego sigue en silencio. %s", error)

    @property
    def label(self):
        if not self.available:
            return "SIN AUDIO"
        return "M: ACTIVAR" if self.muted else "M: SILENCIAR"

    def toggle(self):
        if not self.available:
            return
        self.muted = not self.muted
        self._sync_playback()

    def _sync_playback(self):
        try:
            if self.muted or self.paused:
                self.music.pause()
                self.collect.stop()
                self.defeat.stop()
            else:
                self.music.unpause()
        except pygame.error as error:
            self._disable(error)

    def on_update(self, game: Game, previous_phase: str, previous_score: int):
        """Reacciona una vez a los cambios del fotograma, sin conservar una cola."""
        if self.available and self.paused != (game.phase == PAUSED):
            self.paused = game.phase == PAUSED
            self._sync_playback()
        if not self.available or self.muted or self.paused:
            return
        try:
            if previous_phase == GAME_OVER and game.phase == PLAYING:
                self.defeat.stop()
            if game.phase == GAME_OVER:
                if previous_phase != GAME_OVER:
                    self.collect.stop()
                    self.defeat.play()
                return
            for _ in range((game.score - previous_score) // CRYSTAL_POINTS):
                self.collect.play()
        except pygame.error as error:
            self._disable(error)
