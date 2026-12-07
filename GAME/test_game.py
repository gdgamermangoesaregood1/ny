import os
import unittest
from copy import copy
from collections import defaultdict, deque

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame

from .game import Game, HEIGHT, WIDTH
from .cinematics import SCENE_LENGTHS
from .world import Explorer, Ghost, PATROL_FRAMES, SLEEP_FRAMES, STUN_FRAMES, TRAIN_FRAMES, create_levels


def key_event(key: int) -> pygame.event.Event:
    return pygame.event.Event(pygame.KEYDOWN, key=key)


class GameTests(unittest.TestCase):
    def make_game(self):
        game = Game()
        game.load_level(0)
        return game

    def replay_course(self, game, targets):
        keys = defaultdict(bool, {pygame.K_d: True})
        for target in targets:
            plan = None
            for runway in range(61):
                if plan is not None:
                    break
                for second in (-1, 8, 16, 24, 32, 40):
                    player = copy(game.player)
                    player.rect = game.player.rect.copy()
                    actions = []
                    for frame in range(runway + 110):
                        dx = 2 if player.rect.centerx < target.centerx else 0
                        jump = frame == runway or (second >= 0 and frame == runway + second)
                        player.step(dx, jump, game.level)
                        actions.append((dx, jump))
                        if (player.rect.collidelist(game.level.hazards) != -1
                                or player.rect.bottom > (game.level.water_y or HEIGHT)):
                            break
                        if frame >= runway and player.on_ground:
                            if (player.rect.bottom == target.top
                                    and target.left <= player.rect.centerx <= target.right):
                                plan = actions
                            break
                    if plan is not None:
                        break
            self.assertIsNotNone(plan, (game.level.name, game.player.rect, target))
            for dx, jump in plan:
                keys[pygame.K_d] = bool(dx)
                game.update(keys, [key_event(pygame.K_SPACE)] if jump else [])
                self.assertEqual(game.message_time, 0, game.message)
                if game.friend is not None:
                    self.assertEqual(game.friend.rect.collidelist(game.level.platforms), -1)
                    self.assertLessEqual(game.friend.rect.bottom, game.level.water_y)

    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((WIDTH, HEIGHT))

    @classmethod
    def tearDownClass(cls):
        pygame.quit()

    def test_double_jump_limit_and_landing_reset(self):
        level = create_levels()[0]
        player = Explorer(level.spawn)
        player.step(0, True, level)
        for _ in range(10):
            player.step(0, False, level)
        player.step(0, True, level)
        self.assertEqual(player.jumps, 2)
        previous = player.vel_y
        player.step(0, True, level)
        self.assertGreater(player.vel_y, previous)
        for _ in range(100):
            player.step(0, False, level)
        self.assertTrue(player.on_ground)
        self.assertEqual(player.jumps, 0)
        player.step(0, True, level)
        self.assertLess(player.vel_y, 0)

    def test_walk_off_ledge_only_allows_one_air_jump(self):
        level = create_levels()[0]
        player = Explorer((145, 130))
        player.on_ground = False
        player.step(0, True, level)
        self.assertEqual(player.jumps, 2)
        previous = player.vel_y
        player.step(0, True, level)
        self.assertGreater(player.vel_y, previous)

    def test_fast_fall_and_ceiling_collision(self):
        level = create_levels()[1]
        player = Explorer((210, 30))
        player.vel_y = 120
        player.step(0, False, level)
        self.assertEqual(player.rect.bottom, 90)
        player.rect.topleft = (210, 102)
        player.on_ground = False
        player.jumps = 1
        player.step(0, True, level)
        self.assertEqual(player.rect.top, 100)
        self.assertEqual(player.vel_y, 0)

    def test_every_platform_gap_has_a_safe_replayable_jump(self):
        for level in create_levels()[:2]:
            for source, target in zip(level.platforms, level.platforms[1:]):
                reachable = False
                for start_x in range(source.left, source.right - 9, 4):
                    if reachable:
                        break
                    for second_jump in (-1, 8, 16, 24, 32):
                        player = Explorer((start_x, source.top - 20))
                        if player.rect.collidelist(level.hazards) != -1:
                            continue
                        for frame in range(100):
                            dx = 2 if player.rect.centerx < target.centerx else 0
                            player.step(dx, frame == 0 or frame == second_jump, level)
                            if (player.rect.collidelist(level.hazards) != -1
                                    or player.rect.bottom > (level.water_y or HEIGHT)):
                                break
                            if player.on_ground:
                                if (player.rect.bottom == target.top
                                        and player.rect.right > target.left
                                        and player.rect.left < target.right):
                                    reachable = True
                                break
                        if reachable:
                            break
                self.assertTrue(reachable, (level.name, source, target))

    def test_harder_courses_are_playable_from_spawn_without_resetting_position(self):
        for index in (0, 1):
            game = self.make_game()
            game.load_level(index)
            targets = game.level.platforms[1:]
            self.replay_course(game, targets)
            # Cross the final deck's spikes, not just its first landing.
            self.replay_course(game, [pygame.Rect(game.level.exit.x, 150, 20, 30)])
            self.assertEqual(game.level_index, index)

    def test_precision_courses_require_double_jumps(self):
        for level in create_levels()[:2]:
            self.assertGreaterEqual(len(level.platforms), 12)
            self.assertGreaterEqual(sum(p.width <= 44 for p in level.platforms), 10)
            required = 0
            for source, target in zip(level.platforms, level.platforms[1:]):
                self.assertGreaterEqual(target.left - source.right, 75)
                single_jump_possible = False
                for start_x in range(source.left, source.right - 9):
                    player = Explorer((start_x, source.top - 20))
                    for frame in range(100):
                        player.step(2, frame == 0, level)
                        if player.on_ground:
                            single_jump_possible |= (
                                player.rect.bottom == target.top
                                and player.rect.right > target.left
                                and player.rect.left < target.right)
                            break
                required += not single_jump_possible
            self.assertGreaterEqual(required, 3)

    def test_archive_walls_can_be_crossed_in_both_directions(self):
        level = create_levels()[2]
        for wall in level.platforms[1:]:
            for direction in (-1, 1):
                start_x = wall.left - 35 if direction == 1 else wall.right + 25
                player = Explorer((start_x, 130))
                for frame in range(65):
                    player.step(direction * 2, frame in (0, 12), level)
                    self.assertEqual(player.rect.collidelist(level.platforms), -1)
                self.assertTrue(player.on_ground)
                if direction == 1:
                    self.assertGreaterEqual(player.rect.left, wall.right)
                else:
                    self.assertLessEqual(player.rect.right, wall.left)

    def test_ghost_range_cone_direction_and_wall_occlusion(self):
        ghost = Ghost((100, 200))
        player = Explorer((150, 130))
        self.assertTrue(ghost.can_see(player, []))
        self.assertFalse(ghost.can_see(player, [pygame.Rect(130, 100, 10, 50)]))
        player.rect.x = 230
        self.assertFalse(ghost.can_see(player, []))
        player.rect.topleft = (150, 40)
        self.assertFalse(ghost.can_see(player, []))
        player.rect.topleft = (70, 130)
        self.assertFalse(ghost.can_see(player, []))
        ghost.facing = -1
        self.assertTrue(ghost.can_see(player, []))

    def test_sneaking_delays_detection_and_cover_clears_alert(self):
        level = create_levels()[2]
        player = Explorer((360, 130))
        walking, sneaking = Ghost((270, 420)), Ghost((270, 420))
        for _ in range(14):
            self.assertFalse(walking.update(player, level, False))
            self.assertFalse(sneaking.update(player, level, True))
        self.assertTrue(walking.update(player, level, False))
        self.assertFalse(sneaking.update(player, level, True))
        self.assertEqual(sneaking.alert, 15)
        player.rect.x = 200
        for _ in range(10):
            sneaking.update(player, level, True)
        self.assertEqual(sneaking.alert, 0)

    def test_patrol_sleeps_after_ten_seconds_for_four_seconds(self):
        level = create_levels()[2]
        player = Explorer((25, 130))
        ghost = Ghost((270, 420))
        for _ in range(PATROL_FRAMES - 1):
            ghost.update(player, level, False)
        self.assertEqual(ghost.sleep_time, 0)
        ghost.update(player, level, False)
        self.assertEqual(ghost.sleep_time, SLEEP_FRAMES)
        x = ghost.x
        player.rect.topleft = ghost.rect.topleft
        for _ in range(SLEEP_FRAMES):
            self.assertFalse(ghost.update(player, level, False))
            self.assertEqual(ghost.x, x)
        player.rect.x = 25
        ghost.update(player, level, False)
        self.assertNotEqual(ghost.x, x)

    def test_stun_lasts_three_seconds_and_is_limited_per_ghost(self):
        level = create_levels()[2]
        player = Explorer((25, 130))
        ghost, other = Ghost((270, 420)), Ghost((510, 670))
        for use in range(3):
            self.assertTrue(ghost.stun())
            self.assertFalse(ghost.stun(), "An ongoing stun must not consume another charge")
            x, patrol_time = ghost.x, ghost.patrol_time
            self.assertEqual(ghost.stuns_used, use + 1)
            for _ in range(STUN_FRAMES):
                self.assertFalse(ghost.update(player, level, False))
                self.assertEqual(ghost.x, x)
            self.assertEqual(ghost.stun_time, 0)
            self.assertEqual(ghost.patrol_time, patrol_time)
        self.assertFalse(ghost.stun())
        self.assertTrue(other.stun())

    def test_flashlight_stun_requires_power_aim_and_clear_line_of_sight(self):
        game = self.make_game()
        game.load_level(2)
        game.player.rect.x = 270
        ghost = game.ghosts[0]
        ghost.x = 335
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)
        mouse = (ghost.rect.centerx - game.camera(), ghost.rect.centery)
        game.flashlight = False
        game.update(defaultdict(bool), [click], mouse)
        self.assertEqual(ghost.stuns_used, 0)
        game.flashlight = True
        game.update(defaultdict(bool), [click], (0, 20))
        self.assertEqual(ghost.stuns_used, 0)
        wall = pygame.Rect(310, 100, 10, 50)
        game.level.platforms.append(wall)
        game.update(defaultdict(bool), [click], mouse)
        self.assertEqual(ghost.stuns_used, 0)
        game.level.platforms.remove(wall)
        game.update(defaultdict(bool), [click], mouse)
        self.assertEqual(ghost.stuns_used, 1)
        self.assertEqual(ghost.stun_time, STUN_FRAMES - 1)

    def test_closet_hides_player_and_disables_movement_and_stuns(self):
        game = self.make_game()
        game.load_level(2)
        closet = game.level.closets[0]
        game.player.rect.centerx = closet.centerx
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertTrue(game.player.hidden)
        rect = game.player.rect.copy()
        game.ghosts[0].x = game.player.rect.x
        keys = defaultdict(bool, {pygame.K_d: True})
        game.update(keys, [key_event(pygame.K_SPACE)])
        self.assertEqual(game.player.rect, rect)
        self.assertEqual(game.message, "HIDDEN. E: LEAVE THE CLOSET.")
        self.assertFalse(game.ghosts[0].can_see(game.player, []))
        game.ghosts[0].x = 270
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertFalse(game.player.hidden)

    def test_palace_round_trip_and_prison_lever_are_reachable_past_live_guards(self):
        game = self.make_game()
        game.load_level(2)
        game.flashlight = True
        keys = defaultdict(bool)

        def travel(destination):
            jump_age = 100
            for _ in range(1800):
                if abs(game.player.rect.x - destination) <= 2:
                    return
                direction = 1 if destination > game.player.rect.x else -1
                keys[pygame.K_d], keys[pygame.K_a] = direction == 1, direction == -1
                events = []
                ahead = [
                    wall for wall in game.level.platforms
                    if wall.top < 150 and (
                        0 <= wall.left - game.player.rect.right < 32 if direction == 1
                        else 0 <= game.player.rect.left - wall.right < 32)
                ]
                if game.player.on_ground and ahead:
                    events.append(key_event(pygame.K_SPACE))
                    jump_age = 0
                elif jump_age == 12 and game.player.jumps == 1:
                    events.append(key_event(pygame.K_SPACE))
                jump_age += 1
                aim = (160 + direction * 100, 135)
                for ghost in game.ghosts:
                    target = (ghost.rect.centerx - game.camera(), ghost.rect.centery)
                    if not ghost.stun_time and not ghost.sleep_time and game.beam_hits(ghost.rect.center, target):
                        aim = target
                        events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1))
                        break
                game.update(keys, events, aim)
                self.assertFalse(game.message.startswith(("A GHOST", "YOU FELL", "THE LAVA")), game.message)
            self.fail(("Could not reach destination", game.player.rect, destination))

        travel(1008)
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertTrue(game.has_manuscript)
        travel(20)
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertEqual(game.scene, "rescue_preview")
        game.finish_scene()
        travel(game.level.control_door.x)
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 5)
        travel(game.level.button.x)
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertEqual(game.scene, "lever_rise")
        game.finish_scene()
        self.assertTrue(all(ghost.chasing for ghost in game.ghosts))
        travel(20)
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 3)
        self.assertTrue(game.lever_unlocked)
        travel(780)
        game.update(defaultdict(bool), [key_event(pygame.K_e)])
        self.assertEqual(game.scene, "cage_drop")

    def test_rescued_companion_replays_platforming_and_death_resets_bridge(self):
        game = self.make_game()
        game.load_level(3)
        game.start_scene("cage_drop")
        game.finish_scene()
        game.message_time = 0
        self.replay_course(game, [
            pygame.Rect(940, 150, 60, 30),
            *[p for p in game.level.platforms if p.x >= 1090],
        ])
        for _ in range(30):
            game.update(defaultdict(bool), [])
        self.assertEqual(game.friend.rect, game.player.rect)
        game.player.rect.topleft = (1050, 155)
        game.update(defaultdict(bool), [])
        self.assertIsNone(game.friend)
        self.assertNotIn(game.level.bridge, game.level.platforms)
        self.assertTrue(game.has_manuscript)

    def test_cutscenes_freeze_controls_pan_and_complete_automatically(self):
        game = Game()
        keys = defaultdict(bool, {pygame.K_d: True})
        original = game.player.rect.copy()
        for _ in range(SCENE_LENGTHS["intro"]):
            game.update(keys, [key_event(pygame.K_SPACE)])
        self.assertIsNone(game.scene)
        self.assertEqual(game.player.rect, original)
        game.load_level(1)
        game.start_scene("sewer_flight")
        for _ in range(240):
            game.update(keys, [])
        self.assertEqual(game.camera(), game.level.width - WIDTH)
        for _ in range(120):
            game.update(keys, [])
        self.assertIsNone(game.scene)
        self.assertEqual(game.player.rect.topleft, game.level.spawn)
        self.assertEqual(game.camera(), 0)
        game.load_level(3)
        game.start_scene("cage_drop")
        for _ in range(SCENE_LENGTHS["cage_drop"]):
            game.update(keys, [])
        self.assertIsNotNone(game.friend)
        game.start_scene("train")
        for _ in range(SCENE_LENGTHS["train"] + SCENE_LENGTHS["ending"]):
            game.update(keys, [])
        self.assertTrue(game.completed)

    def test_story_rescue_train_and_restart(self):
        game = Game()
        keys = defaultdict(bool)
        game.update(keys, [key_event(pygame.K_RETURN)])
        self.assertIsNone(game.scene)
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 0)
        self.assertEqual(game.scene, "manhole")
        initial_y = game.player.rect.y
        for _ in range(30):
            game.update(keys, [])
        self.assertGreater(game.player.rect.y, initial_y)
        for _ in range(SCENE_LENGTHS["manhole"] - 30):
            game.update(keys, [])
        self.assertEqual(game.level_index, 1)
        self.assertEqual(game.scene, "sewer_flight")
        game.update(keys, [key_event(pygame.K_RETURN)])
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 2)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertFalse(game.completed)
        game.player.rect.bottomleft = (1008, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertTrue(game.has_manuscript)
        self.assertFalse(game.completed)
        game.player.rect.bottomleft = (20, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 3)
        self.assertTrue(game.has_manuscript)
        self.assertEqual(game.scene, "rescue_preview")
        game.update(keys, [key_event(pygame.K_RETURN)])
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertFalse(game.completed)
        self.assertIsNone(game.scene)
        game.player.rect.bottomleft = (game.level.lever.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertIsNone(game.scene)
        self.assertFalse(game.lever_unlocked)
        game.player.rect.bottomleft = (game.level.control_door.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 5)
        game.player.rect.bottomleft = (game.level.button.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.scene, "lever_rise")
        game.update(keys, [key_event(pygame.K_RETURN)])
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 3)
        game.player.rect.bottomleft = (game.level.lever.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.scene, "cage_drop")
        self.assertIn(game.level.bridge, game.level.platforms)
        game.update(keys, [key_event(pygame.K_RETURN)])
        self.assertIsNotNone(game.friend)
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.update(keys, [key_event(pygame.K_e)])
        self.assertIsNone(game.scene, "The subway must wait for the companion")
        for _ in range(31):
            game.update(keys, [])
        game.update(keys, [key_event(pygame.K_e)])
        self.assertEqual(game.level_index, 4)
        self.assertEqual(game.scene, "station_drop")
        self.assertFalse(game.completed)
        game.update(keys, [key_event(pygame.K_RETURN)])
        sprint = defaultdict(bool, {pygame.K_d: True, pygame.K_LSHIFT: True})
        for _ in range(600):
            game.update(sprint, [])
            if game.scene:
                break
        self.assertEqual(game.scene, "train")
        game.update(keys, [key_event(pygame.K_RETURN)])
        self.assertEqual(game.scene, "ending")
        game.update(keys, [key_event(pygame.K_RETURN)])
        self.assertTrue(game.completed)
        game.update(keys, [key_event(pygame.K_r)])
        self.assertFalse(game.completed)
        self.assertEqual(game.level_index, 0)
        self.assertEqual(game.scene, "intro")

    def test_water_spikes_and_ghost_death_reset_current_level(self):
        keys = defaultdict(bool)
        for cause in ("water", "spikes", "ghost"):
            game = self.make_game()
            if cause == "water":
                game.load_level(1)
                game.player.rect.topleft = (140, 150)
            elif cause == "spikes":
                game.player.rect.bottomleft = (90, 150)
            else:
                game.load_level(2)
                game.has_manuscript = True
                game.player.rect.topleft = game.ghosts[0].rect.topleft
            index = game.level_index
            game.update(keys, [])
            self.assertEqual(game.level_index, index)
            self.assertEqual(game.player.rect.topleft, game.level.spawn)
            self.assertFalse(game.has_manuscript)
            self.assertTrue(game.message_time)

    def test_control_room_button_unlocks_lever_only_after_return_and_keeps_prison_guards(self):
        game = self.make_game()
        game.load_level(3)
        guards = game.ghosts
        guards[0].stuns_used = 2
        guards[0].x = 350
        game.player.rect.bottomleft = (game.level.lever.x, 150)
        game.interact()
        self.assertIsNone(game.scene)
        self.assertIsNone(game.friend)
        self.assertIn("LOCKED", game.message)
        game.player.rect.bottomleft = (game.level.control_door.x, 150)
        game.interact()
        self.assertEqual(game.level_index, 5)
        self.assertIs(game.prison_ghosts, guards)
        game.player.rect.bottomleft = (game.level.button.x, 150)
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)
        game.update(defaultdict(bool), [click],
                    (game.level.button.centerx - game.camera(), game.level.button.centery))
        self.assertEqual(game.scene, "lever_rise")
        self.assertFalse(game.lever_unlocked)
        for _ in range(SCENE_LENGTHS["lever_rise"]):
            game.update(defaultdict(bool), [])
        self.assertTrue(game.button_pressed)
        self.assertFalse(game.lever_unlocked)
        self.assertTrue(all(ghost.chasing for ghost in game.ghosts))
        game.interact()
        self.assertIsNone(game.scene, "The same button must not restart the cutscene")
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.interact()
        self.assertEqual(game.level_index, 3)
        self.assertTrue(game.lever_unlocked)
        self.assertIs(game.ghosts, guards)
        self.assertEqual(game.ghosts[0].stuns_used, 2)
        self.assertEqual(game.ghosts[0].x, 350)
        self.assertFalse(any(ghost.chasing for ghost in game.ghosts))
        game.player.rect.bottomleft = (game.level.lever.x, 150)
        game.interact()
        self.assertEqual(game.scene, "cage_drop")
        self.assertIn(game.level.bridge, game.level.platforms)

    def test_control_room_death_resets_button_but_completed_unlock_survives_prison_retry(self):
        game = self.make_game()
        game.load_level(3)
        game.player.rect.bottomleft = (game.level.control_door.x, 150)
        game.interact()
        checkpoint = game.prison_ghosts
        game.player.rect.bottomleft = (game.level.button.x, 150)
        game.interact()
        game.finish_scene()
        game.ghosts[0].x, game.ghosts[0].y = game.player.rect.topleft
        game.update(defaultdict(bool), [])
        self.assertEqual(game.level_index, 5)
        self.assertFalse(game.button_pressed)
        self.assertFalse(game.lever_unlocked)
        self.assertIs(game.prison_ghosts, checkpoint)
        self.assertFalse(any(ghost.chasing for ghost in game.ghosts))
        game.player.rect.bottomleft = (game.level.button.x, 150)
        game.interact()
        game.finish_scene()
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.interact()
        game.player.rect.top = HEIGHT
        game.update(defaultdict(bool), [])
        self.assertEqual(game.level_index, 3)
        self.assertTrue(game.lever_unlocked)
        game.update(defaultdict(bool), [key_event(pygame.K_r)])
        self.assertFalse(game.lever_unlocked)
        self.assertIsNone(game.prison_ghosts)

    def test_control_room_can_be_left_without_pressing_button_and_cannot_be_activated_remotely(self):
        game = self.make_game()
        game.load_level(3)
        game.player.rect.bottomleft = (game.level.control_door.x, 150)
        game.interact()
        click = pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1)
        game.update(defaultdict(bool), [click],
                    (game.level.button.centerx - game.camera(), game.level.button.centery))
        self.assertIsNone(game.scene)
        self.assertFalse(game.button_pressed)
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.interact()
        self.assertEqual(game.level_index, 3)
        self.assertFalse(game.lever_unlocked)
        self.assertIsNone(game.prison_ghosts)

    def test_cage_release_starts_a_chase_that_crosses_gaps_and_can_be_stunned(self):
        game = self.make_game()
        game.load_level(3)
        ghost = game.ghosts[-1]
        ghost.sleep_time = 100
        game.start_scene("cage_drop")
        game.finish_scene()
        self.assertTrue(ghost.chasing)
        self.assertEqual(ghost.sleep_time, 0)
        before_x, before_y = ghost.x, ghost.y
        game.player.rect.y = 80
        for _ in range(20):
            ghost.update(game.player, game.level, False)
        self.assertGreater(ghost.x, before_x)
        self.assertLess(ghost.y, before_y)
        self.assertTrue(ghost.stun())
        x, y = ghost.x, ghost.y
        for _ in range(STUN_FRAMES):
            self.assertFalse(ghost.update(game.player, game.level, False))
        self.assertEqual((ghost.x, ghost.y), (x, y))
        ghost.update(game.player, game.level, False)
        self.assertGreater(ghost.x, x)
        ghost.x, ghost.y = game.player.rect.topleft
        self.assertTrue(ghost.update(game.player, game.level, False))
        game.player.hidden = True
        self.assertFalse(ghost.update(game.player, game.level, False))

    def test_station_drop_is_physical_and_sprinting_beats_the_train_with_live_ghosts(self):
        game = self.make_game()
        game.load_level(4)
        game.start_scene("station_drop")
        y = game.player.rect.y
        for _ in range(SCENE_LENGTHS["station_drop"]):
            game.update(defaultdict(bool), [])
        self.assertGreater(game.player.rect.y, y)
        self.assertEqual(game.player.rect.bottom, 75)
        self.assertEqual(game.train_time, TRAIN_FRAMES)
        self.assertTrue(all(ghost.chasing for ghost in game.ghosts))
        self.assertIsNotNone(game.friend)
        keys = defaultdict(bool, {pygame.K_d: True, pygame.K_LSHIFT: True})
        start_x = game.player.rect.x
        game.update(keys, [])
        self.assertEqual(game.player.rect.x - start_x, 3)
        fell_to_platform = False
        for _ in range(600):
            game.update(keys, [])
            self.assertFalse(game.message.startswith(("A GHOST", "YOU FELL", "YOU MISSED")), game.message)
            self.assertEqual(game.player.rect.collidelist(game.level.platforms), -1)
            self.assertEqual(game.friend.rect.collidelist(game.level.platforms), -1)
            fell_to_platform |= game.player.rect.bottom == 150
            if game.scene == "train":
                break
        self.assertTrue(fell_to_platform)
        self.assertEqual(game.scene, "train")
        self.assertGreater(game.train_time, 0)
        self.assertFalse(game.completed)
        for _ in range(SCENE_LENGTHS["train"] + SCENE_LENGTHS["ending"]):
            game.update(keys, [])
        self.assertTrue(game.completed)

    def test_station_timeout_and_capture_retry_from_station_with_rescued_friend(self):
        for cause in ("timeout", "capture"):
            game = self.make_game()
            game.load_level(4)
            if cause == "timeout":
                game.train_time = 1
            else:
                game.ghosts[0].x, game.ghosts[0].y = game.player.rect.topleft
            game.update(defaultdict(bool), [])
            self.assertEqual(game.level_index, 4)
            self.assertEqual(game.player.rect.topleft, game.level.spawn)
            self.assertIsNotNone(game.friend)
            self.assertTrue(game.has_manuscript)
            self.assertTrue(all(ghost.chasing for ghost in game.ghosts))
            self.assertEqual(game.train_time, TRAIN_FRAMES)
            self.assertIn("TRAIN" if cause == "timeout" else "CAUGHT", game.message)

    def test_chase_stun_allowances_survive_automatic_station_transition(self):
        game = self.make_game()
        game.load_level(3)
        game.start_scene("cage_drop")
        game.finish_scene()
        game.ghosts[0].stuns_used = 2
        game.player.rect.bottomleft = (game.level.exit.x - 2, 150)
        game.friend_trail = deque((game.player.rect.copy(), 1) for _ in range(30))
        game.update(defaultdict(bool, {pygame.K_d: True}), [])
        self.assertEqual(game.scene, "station_drop")
        self.assertEqual(game.ghosts[0].stuns_used, 2)
        self.assertEqual(game.ghosts[1].stuns_used, 0)

    def test_flashlight_toggle_aim_ambient_and_wall_shadow(self):
        game = self.make_game()
        surface = pygame.Surface((WIDTH, HEIGHT))
        surface.fill((100, 100, 100))
        game.flashlight = False
        game.draw_darkness(surface, (130, 135))
        ambient = surface.get_at((70, 135))[0]
        self.assertGreater(ambient, 15)
        game.update(defaultdict(bool), [key_event(pygame.K_f)])
        self.assertTrue(game.flashlight)
        surface.fill((100, 100, 100))
        game.draw_darkness(surface, (130, 135))
        self.assertGreater(surface.get_at((70, 135))[0], ambient + 30)
        surface.fill((100, 100, 100))
        game.draw_darkness(surface, (30, 60))
        self.assertEqual(surface.get_at((70, 135))[0], ambient)
        game.level.platforms.append(pygame.Rect(50, 90, 10, 60))
        surface.fill((100, 100, 100))
        game.draw_darkness(surface, (130, 135))
        self.assertEqual(surface.get_at((70, 135))[0], ambient)

    def test_sewers_and_palace_only_reveal_player_circle_and_aimed_beam(self):
        game = self.make_game()
        surface = pygame.Surface((WIDTH, HEIGHT))
        font = pygame.font.Font(None, 12)
        for index in (1, 2, 5):
            with self.subTest(level=index):
                game.load_level(index)
                game.flashlight_prompt = False
                game.flashlight = False
                surface.fill((100, 100, 100))
                game.draw_darkness(surface, (130, 135))
                self.assertGreater(surface.get_at((30, 140))[0], 50)
                pygame.draw.circle(surface, (0, 0, 0), (30, 135), 17)
                self.assertEqual(pygame.image.tobytes(surface, "RGB"),
                                 bytes(WIDTH * HEIGHT * 3))
                game.draw(surface, font, (130, 135))
                world = surface.subsurface((50, 50, WIDTH - 50, 116))
                self.assertEqual(pygame.image.tobytes(world, "RGB"), bytes((WIDTH - 50) * 116 * 3))
                hud = surface.subsurface((0, 0, WIDTH, 31))
                self.assertNotEqual(pygame.image.tobytes(hud, "RGB"), bytes(WIDTH * 31 * 3))
                game.update(defaultdict(bool), [key_event(pygame.K_f)])
                surface.fill((100, 100, 100))
                game.draw_darkness(surface, (130, 135))
                self.assertGreater(surface.get_at((70, 135))[0], 50)
                self.assertEqual(surface.get_at((70, 100))[:3], (0, 0, 0))
                self.assertGreater(surface.get_at((20, 140))[0], 20)
                surface.fill((100, 100, 100))
                game.draw_darkness(surface, (30, 60))
                self.assertEqual(surface.get_at((70, 135))[:3], (0, 0, 0))
                self.assertGreater(surface.get_at((30, 70))[0], 50)
                game.level.platforms.append(pygame.Rect(50, 90, 10, 60))
                surface.fill((100, 100, 100))
                game.draw_darkness(surface, (130, 135))
                self.assertEqual(surface.get_at((70, 135))[:3], (0, 0, 0))
                game.player.rect.x = 400
                game.flashlight = False
                surface.fill((100, 100, 100))
                game.draw_darkness(surface, (260, 135))
                self.assertGreater(surface.get_at((160, 140))[0], 50)
                self.assertEqual(surface.get_at((30, 135))[:3], (0, 0, 0))
        for index in (0, 3):
            game.load_level(index)
            game.flashlight = False
            surface.fill((100, 100, 100))
            game.draw_darkness(surface, (130, 135))
            self.assertGreater(surface.get_at((70, 135))[0], 15)

    def test_beam_and_player_glow_gradually_fade_to_black(self):
        game = self.make_game()
        game.load_level(1)
        game.player.rect.y = 95
        game.level.platforms.clear()
        game.flashlight = True
        surface = pygame.Surface((WIDTH, HEIGHT))
        surface.fill((100, 100, 100))
        game.draw_darkness(surface, (150, 100))
        along = [surface.get_at((x, 100))[0] for x in (60, 160, 300)]
        self.assertGreater(along[0], along[1] + 8)
        self.assertGreater(along[1], along[2] + 8)
        across = [surface.get_at((130, y))[0] for y in (100, 125, 150, 175)]
        self.assertGreater(across[0], across[1] + 8)
        self.assertGreater(across[1], across[2] + 8)
        self.assertGreater(across[2], across[3] + 8)
        self.assertEqual(across[3], 0)
        self.assertEqual(surface.get_at((0, 100))[:3], (0, 0, 0))
        game.flashlight = False
        surface.fill((100, 100, 100))
        game.draw_darkness(surface, (150, 100))
        glow = [surface.get_at((x, 100))[0] for x in (30, 38, 45, 48)]
        self.assertGreater(glow[0], glow[1] + 8)
        self.assertGreater(glow[1], glow[2] + 8)
        self.assertEqual(glow[3], 0)

    def test_powerful_beam_reveals_every_next_landing_before_jumping(self):
        game = self.make_game()
        surface = pygame.Surface((WIDTH, HEIGHT))
        for index in (0, 1):
            game.load_level(index)
            game.flashlight = True
            for source, target in zip(game.level.platforms, game.level.platforms[1:]):
                for x in (source.left, source.centerx - 5, source.right - 10):
                    with self.subTest(level=index, source=source, player_x=x):
                        game.player.rect.topleft = (x, source.top - 20)
                        camera = game.camera()
                        surface.fill((0, 0, 0))
                        for platform in game.level.platforms:
                            pygame.draw.rect(surface, (255, 255, 255), platform.move(-camera, 0))
                        aim = (target.left - camera, target.top + 1)
                        game.draw_darkness(surface, aim)
                        landing = pygame.Rect(target.left - camera, target.top, 3, 8)
                        self.assertTrue(surface.get_rect().contains(landing))
                        brightness = max(surface.get_at((px, py))[0]
                                         for px in range(landing.left, landing.right)
                                         for py in range(landing.top, landing.bottom))
                        self.assertGreaterEqual(brightness, 96)
                        # Tall ruins can occlude a drop from the back of a ledge.
                        if index == 1 or x >= source.centerx - 5:
                            self.assertGreaterEqual(brightness, 128)

    def test_flashlight_starts_off_and_sewer_textbox_waits_for_it_to_be_enabled(self):
        game = Game()
        keys = defaultdict(bool)
        self.assertFalse(game.flashlight)
        game.update(keys, [key_event(pygame.K_RETURN)])
        game.player.rect.bottomleft = (game.level.exit.x, 150)
        game.interact()
        game.update(keys, [key_event(pygame.K_RETURN)])
        self.assertEqual(game.scene, "sewer_flight")
        game.update(keys, [key_event(pygame.K_RETURN)])
        self.assertTrue(game.flashlight_prompt)
        surface = pygame.Surface((WIDTH, HEIGHT))
        font = pygame.font.Font(None, 12)
        game.draw(surface, font, (200, 90))
        self.assertEqual(surface.get_at((22, 53))[:3], (232, 219, 168))
        for _ in range(300):
            game.update(keys, [])
        self.assertTrue(game.flashlight_prompt)
        game.update(keys, [key_event(pygame.K_f)])
        self.assertTrue(game.flashlight)
        self.assertFalse(game.flashlight_prompt)
        game.update(keys, [key_event(pygame.K_r)])
        self.assertFalse(game.flashlight)
        self.assertFalse(game.flashlight_prompt)
        game.load_level(1)
        game.start_scene("sewer_flight")
        for _ in range(SCENE_LENGTHS["sewer_flight"]):
            game.update(keys, [])
        self.assertTrue(game.flashlight_prompt)
        game.update(keys, [key_event(pygame.K_f)])
        game.load_level(1)
        self.assertFalse(game.flashlight_prompt)

    def test_every_cutscene_has_fixed_lighting_independent_of_flashlight_and_mouse(self):
        game = self.make_game()
        surface = pygame.Surface((WIDTH, HEIGHT))
        font = pygame.font.Font(None, 12)
        scene_levels = {"intro": 0, "manhole": 0, "sewer_flight": 1,
                        "rescue_preview": 3, "cage_drop": 3, "station_drop": 4,
                        "train": 4, "ending": 4, "lever_rise": 5}
        for scene, index in scene_levels.items():
            with self.subTest(scene=scene):
                game.load_level(index)
                game.flashlight = False
                game.start_scene(scene)
                game.update(defaultdict(bool), [key_event(pygame.K_f)])
                self.assertFalse(game.flashlight)
                game.scene_frame = SCENE_LENGTHS[scene] // 2
                game.draw(surface, font, (0, 0))
                without_light = pygame.image.tobytes(surface, "RGB")
                game.flashlight = True
                game.draw(surface, font, (WIDTH, HEIGHT))
                self.assertEqual(pygame.image.tobytes(surface, "RGB"), without_light)
                surface.fill((100, 100, 100))
                game.draw_darkness(surface, (0, 0))
                self.assertEqual(surface.get_at((160, 90))[:3], (100, 100, 100))

    def test_draw_all_levels_and_win_screen(self):
        game = self.make_game()
        surface = pygame.Surface((WIDTH, HEIGHT))
        font = pygame.font.Font(None, 12)
        for index in range(6):
            game.load_level(index)
            game.draw(surface, font, (200, 90))
            game.player.rect.x = game.level.width - 20
            self.assertEqual(game.camera(), game.level.width - WIDTH)
            game.draw(surface, font, (200, 90))
        game.completed = True
        game.draw(surface, font, (200, 90))
        scene_levels = {"intro": 0, "manhole": 0, "sewer_flight": 1,
                        "rescue_preview": 3, "cage_drop": 3, "station_drop": 4,
                        "train": 4, "ending": 4, "lever_rise": 5}
        for scene, index in scene_levels.items():
            game.load_level(index)
            game.start_scene(scene)
            for elapsed in (0, SCENE_LENGTHS[scene] // 2, SCENE_LENGTHS[scene] - 1):
                game.scene_frame = elapsed
                game.draw(surface, font, (200, 90))


if __name__ == "__main__":
    unittest.main()
