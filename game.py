"""Reglas de Crystal Survivor. No depende de Pygame para poder probarlas con unittest."""

from __future__ import annotations

import math
from dataclasses import dataclass
from random import Random

# Ventana y zona de juego. La franja superior se reserva al marcador para que no tape la acción.
ARENA_SIZE = (960, 540)
HUD_HEIGHT = 40
FIELD = (0, HUD_HEIGHT, ARENA_SIZE[0], ARENA_SIZE[1])  # izquierda, arriba, derecha, abajo

# Paso máximo de simulación. Si la ventana se bloquea, el juego avanza como mucho este tiempo.
MAX_STEP = 0.05

PLAYER_RADIUS = 14
PLAYER_SPEED = 240.0  # píxeles por segundo

CRYSTAL_RADIUS = 11
CRYSTAL_COUNT = 3
CRYSTAL_POINTS = 10
CRYSTAL_CLEARANCE = 40.0  # hueco mínimo entre un cristal nuevo y cualquier otra figura
PICKUP_MEMORY = 0.6  # segundos que se recuerda una recolección, para que la vista dibuje el destello

# Dificultad. La velocidad inicial baja deja tiempo para explicar el objetivo al público.
ENEMY_RADIUS = 15
ENEMY_START_COUNT = 2
ENEMY_INTERVAL = 15.0  # una sombra más por intervalo durante toda la partida
ENEMY_SAFE_DISTANCE = 300.0  # distancia mínima al jugador al aparecer
ENEMY_BASE_SPEED = 80.0
ENEMY_SPEED_GAIN = 1.0  # píxeles por segundo que se suman por cada segundo de partida
ENEMY_MAX_SPEED = 140.0
ENEMY_SPEED_SPREAD = 0.1  # variación individual (±10 %) para que no se muevan en bloque

SPAWN_ATTEMPTS = 60  # intentos acotados para buscar un sitio libre

TITLE, PLAYING, PAUSED, GAME_OVER = "title", "playing", "paused", "game_over"


@dataclass(eq=False)  # cada figura es única: se compara por identidad
class Body:
    x: float
    y: float
    radius: float

    def gap_to(self, other: Body) -> float:
        """Distancia entre los bordes de dos círculos. Negativa si se solapan."""
        return math.hypot(self.x - other.x, self.y - other.y) - self.radius - other.radius

    def touches(self, other: Body) -> bool:
        return self.gap_to(other) < 0


@dataclass(eq=False)
class Enemy(Body):
    speed_factor: float = 1.0


def clamp_to_field(body: Body) -> None:
    left, top, right, bottom = FIELD
    body.x = min(max(body.x, left + body.radius), right - body.radius)
    body.y = min(max(body.y, top + body.radius), bottom - body.radius)


def enemy_target_count(elapsed: float) -> int:
    return ENEMY_START_COUNT + int(elapsed // ENEMY_INTERVAL)


def enemy_speed(elapsed: float) -> float:
    return min(ENEMY_MAX_SPEED, ENEMY_BASE_SPEED + ENEMY_SPEED_GAIN * elapsed)


class Game:
    """Estado de una sesión: pantalla actual, partida en curso y resultado."""

    def __init__(self, rng: Random | None = None) -> None:
        self.rng = rng or Random()
        self.phase = TITLE
        self.reset()

    def reset(self) -> None:
        left, top, right, bottom = FIELD
        self.player = Body((left + right) / 2, (top + bottom) / 2, PLAYER_RADIUS)
        self.score = 0
        self.elapsed = 0.0
        # Estado que la vista usa para animar, sin influir en las reglas.
        self.moving = False
        self.facing = 1  # 1 mira a la derecha, -1 a la izquierda
        self.walk_time = 0.0  # tiempo acumulado caminando, marca el paso de la animación
        self.pickups: list[tuple[float, float, float]] = []  # (x, y, instante) de cada recolección
        self.enemies: list[Enemy] = []
        self.crystals: list[Body] = []
        for _ in range(ENEMY_START_COUNT):
            self.enemies.append(self.spawn_enemy())
        for _ in range(CRYSTAL_COUNT):
            self.crystals.append(self.spawn_crystal())

    # Cambios de pantalla. Cada orden solo actúa en la pantalla que le corresponde.
    def start(self) -> bool:
        if self.phase != TITLE:
            return False
        self.reset()
        self.phase = PLAYING
        return True

    def restart(self) -> bool:
        if self.phase != GAME_OVER:
            return False
        self.reset()
        self.phase = PLAYING
        return True

    def toggle_pause(self) -> None:
        if self.phase == PLAYING:
            self.phase = PAUSED
        elif self.phase == PAUSED:
            self.phase = PLAYING

    def update(self, dt: float, direction: tuple[float, float]) -> None:
        if self.phase != PLAYING:
            return
        dt = min(max(dt, 0.0), MAX_STEP)
        if dt == 0:
            return
        self.elapsed += dt
        self.pickups = [p for p in self.pickups if self.elapsed - p[2] < PICKUP_MEMORY]
        self.move_player(dt, direction)
        while len(self.enemies) < enemy_target_count(self.elapsed):
            self.enemies.append(self.spawn_enemy())
        self.move_enemies(dt)

        # La derrota se comprueba antes que los cristales: un contacto simultáneo no puntúa.
        if any(enemy.touches(self.player) for enemy in self.enemies):
            self.phase = GAME_OVER
            return
        for crystal in [c for c in self.crystals if c.touches(self.player)]:
            self.crystals.remove(crystal)
            self.score += CRYSTAL_POINTS
            self.pickups.append((crystal.x, crystal.y, self.elapsed))
            self.crystals.append(self.spawn_crystal())

    def move_player(self, dt: float, direction: tuple[float, float]) -> None:
        dx, dy = direction
        length = math.hypot(dx, dy)
        self.moving = length > 0
        if dx:
            self.facing = 1 if dx > 0 else -1
        if length > 0:
            self.walk_time += dt
            step = PLAYER_SPEED * dt / length
            self.player.x += dx * step
            self.player.y += dy * step
        clamp_to_field(self.player)

    def move_enemies(self, dt: float) -> None:
        base = enemy_speed(self.elapsed)
        for enemy in self.enemies:
            dx, dy = self.player.x - enemy.x, self.player.y - enemy.y
            distance = math.hypot(dx, dy)
            if distance > 0:
                step = min(base * enemy.speed_factor * dt, distance)
                enemy.x += dx / distance * step
                enemy.y += dy / distance * step
        # Separación sencilla para que las sombras no se fundan en una sola figura.
        for i, a in enumerate(self.enemies):
            for b in self.enemies[i + 1 :]:
                overlap = -a.gap_to(b)
                if overlap <= 0:
                    continue
                distance = math.hypot(b.x - a.x, b.y - a.y)
                # Si coinciden exactamente se separan en horizontal.
                nx, ny = ((b.x - a.x) / distance, (b.y - a.y) / distance) if distance > 0 else (1.0, 0.0)
                push_x, push_y = nx * overlap / 2, ny * overlap / 2
                a.x, a.y = a.x - push_x, a.y - push_y
                b.x, b.y = b.x + push_x, b.y + push_y
        for enemy in self.enemies:
            clamp_to_field(enemy)

    def spawn_enemy(self) -> Enemy:
        """Coloca un enemigo en un borde, a una distancia segura del jugador."""
        left, top, right, bottom = FIELD
        r = ENEMY_RADIUS
        factor = 1 + self.rng.uniform(-ENEMY_SPEED_SPREAD, ENEMY_SPEED_SPREAD)
        for _ in range(SPAWN_ATTEMPTS):
            side = self.rng.randrange(4)
            if side < 2:  # arriba o abajo
                x = self.rng.uniform(left + r, right - r)
                y = top + r if side == 0 else bottom - r
            else:  # izquierda o derecha
                x = left + r if side == 2 else right - r
                y = self.rng.uniform(top + r, bottom - r)
            enemy = Enemy(x, y, r, factor)
            if math.hypot(x - self.player.x, y - self.player.y) >= ENEMY_SAFE_DISTANCE:
                return enemy
        # Respaldo determinista: la esquina más lejana siempre supera la distancia segura.
        corners = [(x, y) for x in (left + r, right - r) for y in (top + r, bottom - r)]
        x, y = max(corners, key=lambda c: math.hypot(c[0] - self.player.x, c[1] - self.player.y))
        return Enemy(x, y, r, factor)

    def spawn_crystal(self) -> Body:
        """Busca un hueco libre con intentos acotados.

        Si ningún intento deja el hueco mínimo, devuelve el sitio más despejado de los probados.
        """
        left, top, right, bottom = FIELD
        r = CRYSTAL_RADIUS
        others = [self.player, *self.enemies, *self.crystals]
        best, best_gap = None, -math.inf
        for _ in range(SPAWN_ATTEMPTS):
            candidate = Body(self.rng.uniform(left + r, right - r), self.rng.uniform(top + r, bottom - r), r)
            gap = min(candidate.gap_to(other) for other in others)
            if gap >= CRYSTAL_CLEARANCE:
                return candidate
            if gap > best_gap:
                best, best_gap = candidate, gap
        return best
