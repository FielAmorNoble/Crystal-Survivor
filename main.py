"""Punto de entrada de Crystal Survivor: ventana, eventos, teclado y ritmo de fotogramas."""

import pygame

from audio import Audio
from game import ARENA_SIZE, PAUSED, PLAYING, Game
from view import View, load_image, upscale

TITLE = "Crystal Survivor"
TARGET_FPS = 60

LEFT_KEYS = (pygame.K_LEFT, pygame.K_a)
RIGHT_KEYS = (pygame.K_RIGHT, pygame.K_d)
UP_KEYS = (pygame.K_UP, pygame.K_w)
DOWN_KEYS = (pygame.K_DOWN, pygame.K_s)
START_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)


def read_direction(pressed) -> tuple[int, int]:
    """Convierte las teclas pulsadas en una dirección de -1 a 1 por eje."""
    dx = any(pressed[k] for k in RIGHT_KEYS) - any(pressed[k] for k in LEFT_KEYS)
    dy = any(pressed[k] for k in DOWN_KEYS) - any(pressed[k] for k in UP_KEYS)
    return dx, dy


def handle_event(game: Game, event: pygame.event.Event, audio: Audio | None = None) -> bool:
    """Aplica un evento a la partida. Devuelve False cuando hay que cerrar la aplicación."""
    if event.type == pygame.QUIT:
        return False
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_ESCAPE:
            if game.phase not in (PLAYING, PAUSED):
                return False
            game.toggle_pause()
        elif event.key == pygame.K_q and game.phase == PAUSED:
            return False
        elif event.key in START_KEYS:
            game.start()
        elif event.key == pygame.K_r:
            game.restart()
        elif event.key == pygame.K_m and audio is not None:
            audio.toggle()
    return True


def main() -> None:
    try:
        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption(TITLE)
        pygame.display.set_icon(upscale(load_image("explorador_quieto.png"), 2))
        screen = pygame.display.set_mode(ARENA_SIZE)
        game = Game()
        view = View(screen.get_size())
        audio = Audio()
        clock = pygame.time.Clock()

        while True:
            dt = clock.tick(TARGET_FPS) / 1000
            previous_phase, previous_score = game.phase, game.score
            for event in pygame.event.get():
                if not handle_event(game, event, audio):
                    return
            if previous_phase != PAUSED:
                game.update(dt, read_direction(pygame.key.get_pressed()))
            audio.on_update(game, previous_phase, previous_score)
            view.draw(screen, game, audio.label)
            pygame.display.flip()
    finally:
        pygame.quit()


if __name__ == "__main__":
    main()
