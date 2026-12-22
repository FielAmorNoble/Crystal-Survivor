"""Pruebas de reglas con tiempo y aleatoriedad controlados."""

import math
import unittest
from random import Random
from unittest.mock import patch

import game
from game import (
    CRYSTAL_CLEARANCE,
    CRYSTAL_COUNT,
    ENEMY_SAFE_DISTANCE,
    ENEMY_START_COUNT,
    FIELD,
    GAME_OVER,
    MAX_STEP,
    PLAYER_SPEED,
    PLAYING,
    TITLE,
    Body,
    Enemy,
    Game,
    enemy_speed,
    enemy_target_count,
)

LEFT, TOP, RIGHT, BOTTOM = FIELD
CENTER = ((LEFT + RIGHT) / 2, (TOP + BOTTOM) / 2)


def new_game(seed: int = 1) -> Game:
    match = Game(Random(seed))
    match.start()
    return match


def isolate(test: unittest.TestCase, match: Game) -> None:
    """Deja al jugador solo en el centro, sin enemigos ni cristales que interfieran.

    También suspende el calendario de apariciones durante la prueba, para que la partida no
    reponga las dos sombras iniciales y el resultado no dependa de la semilla.
    """
    test.enterContext(patch("game.enemy_target_count", return_value=0))
    match.player.x, match.player.y = CENTER
    match.enemies.clear()
    match.crystals.clear()


def inside_field(body: Body) -> bool:
    return (
        LEFT + body.radius <= body.x <= RIGHT - body.radius
        and TOP + body.radius <= body.y <= BOTTOM - body.radius
    )


class MovementTests(unittest.TestCase):
    def travelled(self, direction, dt=0.05):
        match = new_game()
        isolate(self, match)
        match.update(dt, direction)
        return math.hypot(match.player.x - CENTER[0], match.player.y - CENTER[1])

    def test_diagonal_is_not_faster(self):
        straight = self.travelled((1, 0))
        self.assertAlmostEqual(straight, PLAYER_SPEED * 0.05)
        for direction in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, -1)):
            self.assertAlmostEqual(self.travelled(direction), straight)

    def test_no_input_keeps_position(self):
        self.assertEqual(self.travelled((0, 0)), 0)

    def test_long_frame_is_capped(self):
        # Una ventana bloqueada dos segundos no provoca un salto de posición.
        self.assertAlmostEqual(self.travelled((1, 0), dt=2.0), PLAYER_SPEED * MAX_STEP)
        match = new_game()
        isolate(self, match)
        match.update(2.0, (0, 0))
        self.assertAlmostEqual(match.elapsed, MAX_STEP)

    def test_negative_time_is_ignored(self):
        self.assertEqual(self.travelled((1, 0), dt=-1.0), 0)

    def test_player_stays_inside_arena(self):
        for direction in ((1, 1), (-1, -1), (1, -1), (-1, 1)):
            match = new_game()
            isolate(self, match)
            for _ in range(200):
                match.update(MAX_STEP, direction)
                self.assertTrue(inside_field(match.player))
            self.assertEqual(match.phase, PLAYING)
            # Termina pegado a la esquina correspondiente.
            expected_x = RIGHT - match.player.radius if direction[0] > 0 else LEFT + match.player.radius
            expected_y = BOTTOM - match.player.radius if direction[1] > 0 else TOP + match.player.radius
            self.assertAlmostEqual(match.player.x, expected_x)
            self.assertAlmostEqual(match.player.y, expected_y)


class ChaseTests(unittest.TestCase):
    def test_enemy_moves_straight_toward_player(self):
        match = new_game()
        isolate(self, match)
        match.enemies.append(Enemy(CENTER[0] - 300, CENTER[1], 15))
        match.update(0.05, (0, 0))
        enemy = match.enemies[0]
        self.assertAlmostEqual(enemy.y, CENTER[1])
        self.assertAlmostEqual(enemy.x, CENTER[0] - 300 + enemy_speed(0.05) * 0.05)

    def test_enemy_does_not_overshoot(self):
        match = new_game()
        isolate(self, match)
        match.enemies.append(Enemy(CENTER[0] - 1, CENTER[1], 15))
        match.move_enemies(0.05)
        self.assertAlmostEqual(match.enemies[0].x, CENTER[0])

    def test_speed_grows_and_is_capped(self):
        self.assertEqual(enemy_speed(0), game.ENEMY_BASE_SPEED)
        self.assertGreater(enemy_speed(30), enemy_speed(10))
        self.assertEqual(enemy_speed(1000), game.ENEMY_MAX_SPEED)
        self.assertLess(game.ENEMY_MAX_SPEED * (1 + game.ENEMY_SPEED_SPREAD), PLAYER_SPEED)

    def test_enemies_do_not_stack(self):
        match = new_game()
        isolate(self, match)
        match.player.x, match.player.y = LEFT + 20, TOP + 20
        match.enemies += [Enemy(CENTER[0], CENTER[1], 15), Enemy(CENTER[0] + 1, CENTER[1], 15)]
        match.move_enemies(0.05)
        a, b = match.enemies
        self.assertGreaterEqual(a.gap_to(b), -1e-9)

    def test_identical_positions_are_separated(self):
        match = new_game()
        isolate(self, match)
        match.player.x, match.player.y = LEFT + 20, TOP + 20
        match.enemies += [Enemy(CENTER[0], CENTER[1], 15), Enemy(CENTER[0], CENTER[1], 15)]
        match.move_enemies(0)
        a, b = match.enemies
        self.assertGreaterEqual(a.gap_to(b), -1e-9)


class CrystalTests(unittest.TestCase):
    def test_starts_with_three_crystals(self):
        self.assertEqual(len(new_game().crystals), CRYSTAL_COUNT)

    def test_two_crystals_at_different_times_score_twenty(self):
        match = new_game()
        isolate(self, match)
        first = Body(CENTER[0] + 30, CENTER[1], 11)
        second = Body(CENTER[0] - 200, CENTER[1], 11)
        match.crystals += [first, second]

        match.update(0.05, (1, 0))  # toca el primero
        self.assertEqual(match.score, 10)
        self.assertNotIn(first, match.crystals)
        self.assertEqual(len(match.crystals), 2)
        for _ in range(5):  # quieto en el mismo sitio: el reemplazo nace lejos y no puntúa
            match.update(0.05, (0, 0))
        self.assertEqual(match.score, 10)

        match.player.x, match.player.y = second.x, second.y
        match.update(0.05, (0, 0))
        self.assertEqual(match.score, 20)
        self.assertNotIn(second, match.crystals)
        self.assertEqual(len(match.crystals), 2)

    def test_replacement_is_free_of_other_entities(self):
        for seed in range(50):
            match = new_game(seed)
            for crystal in match.crystals:
                others = [match.player, *match.enemies, *(c for c in match.crystals if c is not crystal)]
                for other in others:
                    self.assertGreaterEqual(crystal.gap_to(other), CRYSTAL_CLEARANCE - 1e-9)
                self.assertTrue(inside_field(crystal))
            match.crystals.pop(0)
            replacement = match.spawn_crystal()
            for other in [match.player, *match.enemies, *match.crystals]:
                self.assertGreaterEqual(replacement.gap_to(other), CRYSTAL_CLEARANCE - 1e-9)

    def test_crowded_arena_search_is_bounded(self):
        # Un generador que siempre propone el centro, encima del jugador: la búsqueda debe acabar.
        match = new_game()
        isolate(self, match)
        rng = Random(0)
        with patch.object(rng, "uniform", side_effect=lambda a, b: (a + b) / 2) as uniform:
            match.rng = rng
            crystal = match.spawn_crystal()
        self.assertIsNotNone(crystal)
        self.assertEqual(uniform.call_count, 2 * game.SPAWN_ATTEMPTS)


class EnemySpawnTests(unittest.TestCase):
    def test_starts_with_two_enemies(self):
        self.assertEqual(len(new_game().enemies), ENEMY_START_COUNT)

    def test_spawn_on_border_and_far_from_player(self):
        positions = [CENTER, (LEFT + 14, TOP + 14), (RIGHT - 14, BOTTOM - 14), (LEFT + 14, CENTER[1])]
        for seed in range(30):
            for x, y in positions:
                match = new_game(seed)
                match.player.x, match.player.y = x, y
                enemy = match.spawn_enemy()
                r = enemy.radius
                on_border = math.isclose(enemy.x, LEFT + r) or math.isclose(enemy.x, RIGHT - r) or math.isclose(enemy.y, TOP + r) or math.isclose(enemy.y, BOTTOM - r)
                self.assertTrue(on_border)
                self.assertTrue(inside_field(enemy))
                self.assertGreaterEqual(math.hypot(enemy.x - x, enemy.y - y), ENEMY_SAFE_DISTANCE)

    def test_fallback_corner_is_safe(self):
        match = new_game()
        match.player.x, match.player.y = LEFT + 14, TOP + 14
        rng = Random(0)
        # Siempre propone el borde superior junto al jugador: se usa la esquina opuesta.
        with patch.object(rng, "randrange", return_value=0), patch.object(rng, "uniform", side_effect=lambda a, b: a):
            match.rng = rng
            enemy = match.spawn_enemy()
        self.assertAlmostEqual(enemy.x, RIGHT - enemy.radius)
        self.assertAlmostEqual(enemy.y, BOTTOM - enemy.radius)

    def test_difficulty_thresholds(self):
        expected = {0: 2, 14.99: 2, 15: 3, 29.99: 3, 30: 4, 45: 5, 60: 6, 74.99: 6, 75: 7, 90: 8, 600: 42}
        for elapsed, count in expected.items():
            self.assertEqual(enemy_target_count(elapsed), count, elapsed)

    def test_enemies_keep_joining_after_first_minute(self):
        match = new_game()
        counts = {}
        with patch.object(match, "move_enemies"):  # sin persecución para aislar el calendario
            steps = 0
            while match.elapsed < 91:
                match.update(MAX_STEP, (0, 0))
                steps += 1
                if steps % 20 == 0:
                    counts[round(match.elapsed, 1)] = len(match.enemies)
        self.assertEqual(match.phase, PLAYING)
        self.assertEqual(counts[14.0], 2)
        self.assertEqual(counts[16.0], 3)
        self.assertEqual(counts[31.0], 4)
        self.assertEqual(counts[46.0], 5)
        self.assertEqual(counts[61.0], 6)
        self.assertEqual(counts[76.0], 7)
        self.assertEqual(counts[91.0], 8)


class DefeatAndRestartTests(unittest.TestCase):
    def test_contact_ends_game_before_collecting(self):
        match = new_game()
        isolate(self, match)
        crystal = Body(CENTER[0] + 5, CENTER[1], 11)
        match.crystals.append(crystal)
        match.enemies.append(Enemy(CENTER[0] - 20, CENTER[1], 15))
        match.update(0.05, (0, 0))
        self.assertEqual(match.phase, GAME_OVER)
        self.assertEqual(match.score, 0)
        self.assertIn(crystal, match.crystals)

    def test_game_over_freezes_time_score_and_positions(self):
        match = new_game()
        isolate(self, match)
        match.score = 30
        match.enemies.append(Enemy(CENTER[0] + 20, CENTER[1], 15))
        match.update(0.05, (0, 0))
        frozen = (match.elapsed, match.score, match.player.x, match.player.y, [(e.x, e.y) for e in match.enemies])
        for _ in range(50):
            match.update(0.05, (1, 1))
        self.assertEqual(frozen, (match.elapsed, match.score, match.player.x, match.player.y, [(e.x, e.y) for e in match.enemies]))

    def test_restart_restores_initial_state(self):
        match = new_game()
        match.score, match.elapsed = 40, 70.0
        match.player.x = LEFT + 50
        match.enemies.append(Enemy(match.player.x, match.player.y, 15))
        match.update(0.05, (0, 0))
        self.assertEqual(match.phase, GAME_OVER)

        self.assertTrue(match.restart())
        self.assertEqual(match.phase, PLAYING)
        self.assertEqual((match.score, match.elapsed), (0, 0.0))
        self.assertEqual((match.player.x, match.player.y), CENTER)
        self.assertEqual(len(match.crystals), CRYSTAL_COUNT)
        self.assertEqual(len(match.enemies), ENEMY_START_COUNT)

    def test_repeated_cycles_do_not_accumulate(self):
        match = new_game()
        for _ in range(3):
            match.enemies.append(Enemy(match.player.x, match.player.y, 15))
            match.update(0.05, (0, 0))
            self.assertEqual(match.phase, GAME_OVER)
            match.restart()
            self.assertEqual(len(match.enemies), ENEMY_START_COUNT)
            self.assertEqual(len(match.crystals), CRYSTAL_COUNT)

    def test_commands_only_work_on_their_screen(self):
        match = Game(Random(1))
        self.assertEqual(match.phase, TITLE)
        self.assertFalse(match.restart())
        match.update(0.05, (1, 0))
        self.assertEqual(match.elapsed, 0)
        self.assertTrue(match.start())
        match.update(0.05, (0, 0))
        self.assertFalse(match.start())  # Enter durante la partida no la reinicia
        self.assertFalse(match.restart())  # R durante la partida tampoco
        self.assertGreater(match.elapsed, 0)


class AnimationStateTests(unittest.TestCase):
    """Estado que usa la vista para animar. No debe alterar las reglas."""

    def test_pickup_is_remembered_briefly(self):
        match = new_game()
        isolate(self, match)
        match.crystals.append(Body(CENTER[0] + 20, CENTER[1], 11))
        match.update(0.05, (0, 0))
        self.assertEqual(len(match.pickups), 1)
        x, y, when = match.pickups[0]
        self.assertEqual((x, y, when), (CENTER[0] + 20, CENTER[1], match.elapsed))
        steps = int(game.PICKUP_MEMORY / 0.05) + 1
        for _ in range(steps):
            match.update(0.05, (0, 0))
        self.assertEqual(match.pickups, [])

    def test_restart_clears_effects_and_animation(self):
        match = new_game()
        match.pickups.append((10.0, 10.0, 0.0))
        match.walk_time, match.moving, match.facing = 3.0, True, -1
        match.enemies.append(Enemy(match.player.x, match.player.y, 15))
        match.update(0.05, (0, 0))
        self.assertEqual(match.phase, GAME_OVER)
        match.restart()
        self.assertEqual((match.pickups, match.walk_time, match.moving, match.facing), ([], 0.0, False, 1))

    def test_walk_state_follows_input(self):
        match = new_game()
        isolate(self, match)
        match.update(0.05, (-1, 0))
        self.assertTrue(match.moving)
        self.assertEqual(match.facing, -1)
        self.assertAlmostEqual(match.walk_time, 0.05)
        match.update(0.05, (0, 1))  # vertical: conserva la orientación
        self.assertEqual(match.facing, -1)
        match.update(0.05, (0, 0))
        self.assertFalse(match.moving)
        self.assertAlmostEqual(match.walk_time, 0.10)


if __name__ == "__main__":
    unittest.main()
