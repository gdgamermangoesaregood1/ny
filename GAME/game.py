"""A standalone retro explorer platformer."""

import math
from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import replace

import pygame

if __package__:
    from .cinematics import SCENE_LENGTHS, draw_friend, draw_spirit, draw_story_overlay, zoom
    from .music import Soundtrack
    from .world import Explorer, Ghost, SPRINT_SPEED, TRAIN_FRAMES, WALK_SPEED, create_levels
else:
    from cinematics import SCENE_LENGTHS, draw_friend, draw_spirit, draw_story_overlay, zoom
    from music import Soundtrack
    from world import Explorer, Ghost, SPRINT_SPEED, TRAIN_FRAMES, WALK_SPEED, create_levels


WIDTH, HEIGHT = 320, 180
SCALE = 3
FPS = 60
INK = (13, 17, 27)
CREAM = (232, 219, 168)
BEAM_RANGE = 320
BEAM_ANGLE = 0.6
GLOW_RADIUS = 17


def radial_light(radius: int, strength: int) -> pygame.Surface:
    light = pygame.Surface((radius * 2 + 1, radius * 2 + 1))
    light.fill((0, 0, 0))
    for distance in range(radius, -1, -1):
        brightness = round(strength * (1 - (distance / radius) ** 2))
        pygame.draw.circle(light, (brightness,) * 3, (radius, radius), distance)
    return light


class Game:
    def __init__(self) -> None:
        self.levels = create_levels()
        self.flashlight = False
        self.beam_gradient = radial_light(BEAM_RANGE, 255)
        self.glow_gradient = radial_light(GLOW_RADIUS, 215)
        self.completed = False
        self.lever_unlocked = False
        self.prison_ghosts: list[Ghost] | None = None
        self.message = ""
        self.message_time = 0
        self.frame = 0
        self.load_level(0)
        self.start_scene("intro")

    def load_level(self, index: int) -> None:
        self.level_index = index
        self.level = replace(self.levels[index],
                             platforms=[p.copy() for p in self.levels[index].platforms])
        self.player = Explorer(self.level.spawn)
        self.ghosts = [Ghost(bounds) for bounds in self.level.patrols]
        self.has_manuscript = index >= 3
        self.scene: str | None = None
        self.scene_frame = 0
        self.friend: Explorer | None = None
        self.friend_trail: deque[tuple[pygame.Rect, int]] = deque()
        self.flashlight_prompt = index == 1 and not self.flashlight
        self.train_time = TRAIN_FRAMES
        self.button_pressed = False
        if index == 4:
            self.player.on_ground = False
            self.release_friend()
            for ghost in self.ghosts:
                ghost.y = 10
                ghost.begin_chase(self.player)

    def release_friend(self) -> None:
        self.friend = Explorer(self.player.rect.topleft)
        self.friend_trail = deque((self.player.rect.copy(), self.player.facing)
                                  for _ in range(30))

    def return_to_prison(self) -> None:
        assert self.prison_ghosts is not None
        guards = self.prison_ghosts
        self.lever_unlocked = self.lever_unlocked or self.button_pressed
        self.load_level(3)
        assert self.level.control_door is not None
        self.player.rect.bottomleft = (self.level.control_door.x + 4, 150)
        self.ghosts = guards
        self.prison_ghosts = None
        self.notify("THE LEVER IS READY. E: LOWER THE CAGE." if self.lever_unlocked else
                    "THE LEVER IS STILL LOCKED. FIND THE CONTROL ROOM BUTTON.")

    def start_scene(self, name: str) -> None:
        self.scene, self.scene_frame = name, 0
        if name == "cage_drop" and self.level.bridge is not None:
            self.level.platforms.append(self.level.bridge.copy())

    def finish_scene(self) -> None:
        scene = self.scene
        self.scene = None
        if scene == "manhole":
            self.load_level(1)
            self.start_scene("sewer_flight")
        elif scene == "cage_drop":
            assert self.level.cage is not None
            self.player.rect.midbottom = (self.level.cage.centerx, 150)
            self.player.vel_y = 0
            self.release_friend()
            for ghost in self.ghosts:
                ghost.begin_chase(self.player)
            self.notify("THE GHOSTS HEARD THE CAGE! RUN TO THE SUBWAY!")
        elif scene == "lever_rise":
            self.button_pressed = True
            for ghost in self.ghosts:
                ghost.begin_chase(self.player)
            self.notify("ALARM! GET BACK TO THE DOOR ON THE LEFT!")
        elif scene == "station_drop":
            # Skipping still leaves both characters safely at the shaft landing.
            self.player.rect.bottom = self.level.platforms[0].top
            self.player.vel_y = 0
            self.player.on_ground = True
            self.release_friend()
            self.notify("HOLD SHIFT TO SPRINT RIGHT! THE LAST TRAIN IS LEAVING!")
        elif scene == "train":
            self.start_scene("ending")
        elif scene == "ending":
            self.completed = True

    def notify(self, message: str) -> None:
        self.message, self.message_time = message, 150

    def camera(self) -> int:
        if self.scene == "sewer_flight":
            return round((self.level.width - WIDTH) * min(1, self.scene_frame / 240))
        if self.scene == "rescue_preview" and self.level.cage is not None:
            return round((self.level.cage.centerx - WIDTH // 2)
                         * min(1, self.scene_frame / 120))
        if self.scene == "cage_drop" and self.level.cage is not None:
            return self.level.cage.centerx - WIDTH // 2
        return max(0, min(self.level.width - WIDTH,
                          self.player.rect.centerx - WIDTH // 2))

    def interact(self) -> None:
        if self.completed or self.scene or not self.player.on_ground:
            return
        reach = self.player.rect.inflate(16, 12)
        if self.player.hidden:
            self.player.hidden = False
            self.notify("LEFT THE CLOSET.")
            return
        for closet in self.level.closets:
            if reach.colliderect(closet):
                self.player.hidden = True
                self.player.rect.centerx = closet.centerx
                self.notify("HIDDEN. E: LEAVE THE CLOSET.")
                return
        if self.level.lever is not None and reach.colliderect(self.level.lever):
            if self.friend is None:
                if self.lever_unlocked:
                    self.start_scene("cage_drop")
                else:
                    self.notify("LEVER LOCKED. ENTER THE CONTROL ROOM DOOR NEXT TO IT.")
            return
        if self.level.control_door is not None and reach.colliderect(self.level.control_door):
            if self.lever_unlocked:
                self.notify("CONTROL ROOM CLEARED. USE THE LEVER.")
            else:
                self.prison_ghosts = self.ghosts
                self.load_level(5)
                self.notify("SNEAK RIGHT TO THE BUTTON. E / CLICK: PRESS IT.")
            return
        if self.level.button is not None and reach.colliderect(self.level.button):
            if self.button_pressed:
                self.notify("BUTTON ACTIVE. RETURN TO THE LEFT DOOR!")
            else:
                self.start_scene("lever_rise")
            return
        if (self.level.manuscript is not None and not self.has_manuscript
                and reach.colliderect(self.level.manuscript)):
            self.has_manuscript = True
            self.notify("MANUSCRIPT FOUND. RETURN LEFT TO SAVE YOUR FRIEND!")
        elif reach.colliderect(self.level.exit):
            if self.level_index == 0:
                self.player.rect.centerx = self.level.exit.centerx
                self.start_scene("manhole")
            elif self.level_index == 1:
                self.load_level(2)
            elif self.level_index == 2 and self.has_manuscript:
                self.load_level(3)
                self.start_scene("rescue_preview")
            elif self.level_index == 3:
                if self.friend is not None and abs(self.friend.rect.x - self.player.rect.x) <= 90:
                    hunters = self.ghosts
                    self.load_level(4)
                    for ghost, previous in zip(self.ghosts, hunters):
                        ghost.stuns_used = previous.stuns_used
                        ghost.stun_time = previous.stun_time
                    self.start_scene("station_drop")
                else:
                    self.notify("RESCUE YOUR FRIEND AND WAIT FOR HIM HERE.")
            elif self.level_index == 4:
                if self.friend is not None and abs(self.friend.rect.x - self.player.rect.x) <= 110:
                    self.start_scene("train")
                else:
                    self.notify("WAIT FOR YOUR FRIEND BEFORE BOARDING!")
            elif self.level_index == 5:
                self.return_to_prison()
            else:
                self.notify("FIND THE MANUSCRIPT BEFORE LEAVING.")

    def update(self, keys: Sequence[bool] | Mapping[int, bool],
               events: list[pygame.event.Event], mouse: tuple[int, int] = (200, 90)) -> None:
        self.frame += 1
        self.message_time = max(0, self.message_time - 1)
        jump, interact, burst = False, False, False
        for event in events:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                button = self.level.button
                if (button is not None and not self.scene and not self.player.hidden
                        and self.player.on_ground
                        and self.player.rect.inflate(16, 12).colliderect(button)
                        and button.collidepoint(mouse[0] + self.camera(), mouse[1])):
                    interact = True
                else:
                    burst = True
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_f and not self.scene:
                    self.flashlight = not self.flashlight
                    if self.flashlight:
                        self.flashlight_prompt = False
                elif event.key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
                    jump = True
                elif event.key in (pygame.K_e, pygame.K_DOWN, pygame.K_s):
                    interact = True
                elif event.key == pygame.K_r:
                    self.completed = False
                    self.flashlight = False
                    self.lever_unlocked = False
                    self.prison_ghosts = None
                    self.load_level(0)
                    self.start_scene("intro")
                elif event.key == pygame.K_RETURN and self.scene:
                    self.finish_scene()
                    return
        if self.completed:
            return
        if self.scene:
            self.scene_frame += 1
            if self.scene == "manhole" and self.scene_frame % 4 == 0:
                self.player.rect.y += 1
            elif self.scene == "station_drop":
                self.player.step(0, False, self.level)
                if self.friend is not None:
                    self.friend.step(0, False, self.level)
            if self.scene_frame >= SCENE_LENGTHS[self.scene]:
                self.finish_scene()
            return
        shift = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT])
        sneaking = shift and self.level_index != 4
        direction = int(bool(keys[pygame.K_RIGHT] or keys[pygame.K_d]))
        direction -= int(bool(keys[pygame.K_LEFT] or keys[pygame.K_a]))
        if not self.player.hidden:
            speed = SPRINT_SPEED if self.level_index == 4 and shift else 1 if sneaking else WALK_SPEED
            self.player.step(direction * speed, jump, self.level)
        if burst:
            stunned = False
            if self.flashlight and not self.player.hidden:
                for ghost in self.ghosts:
                    if self.beam_hits(ghost.rect.center, mouse):
                        stunned = ghost.stun() or stunned
            self.notify("FLASHLIGHT STUN!" if stunned else "NO STUN: AIM AT AN AWAKE GHOST (3 USES EACH).")
        cause = None
        if self.level_index == 4:
            self.train_time -= 1
            if self.train_time <= 0:
                cause = "YOU MISSED THE LAST TRAIN! HOLD SHIFT AND TRY AGAIN."
        if self.player.rect.top >= HEIGHT:
            cause = "YOU FELL. TRY THIS LEVEL AGAIN."
        elif self.level.water_y is not None and self.player.rect.bottom > self.level.water_y:
            cause = "THE LAVA IS DEADLY. TRY AGAIN." if self.level.lava else "THE SEWER WATER IS DEADLY. TRY AGAIN."
        elif self.player.rect.collidelist(self.level.hazards) != -1:
            cause = "WATCH OUT FOR BROKEN METAL!"
        for ghost in self.ghosts:
            if ghost.update(self.player, self.level, sneaking):
                cause = ("A GHOST CAUGHT YOU! SPRINT OR STUN IT." if ghost.chasing
                         else "A GHOST FOUND YOU. USE WALLS AND SHIFT.")
        if cause:
            self.load_level(self.level_index)
            self.notify(cause)
            return
        if self.friend is not None:
            self.friend_trail.append((self.player.rect.copy(), self.player.facing))
            self.friend.rect, self.friend.facing = self.friend_trail.popleft()
        if interact:
            self.interact()
        elif self.level_index == 0 and self.player.on_ground and self.player.rect.inflate(8, 12).colliderect(self.level.exit):
            self.interact()
        elif self.level_index == 4 and self.player.rect.colliderect(self.level.exit):
            self.interact()
        elif self.level_index == 3 and self.friend is not None and self.player.rect.colliderect(self.level.exit):
            self.interact()

    def beam_hits(self, target: tuple[int, int], mouse: tuple[int, int]) -> bool:
        origin = (self.player.rect.centerx, self.player.rect.y + 5)
        aim = (mouse[0] + self.camera(), mouse[1])
        angle = math.atan2(aim[1] - origin[1], aim[0] - origin[0])
        target_angle = math.atan2(target[1] - origin[1], target[0] - origin[0])
        difference = (target_angle - angle + math.pi) % (2 * math.pi) - math.pi
        return (math.dist(origin, target) <= BEAM_RANGE and abs(difference) <= BEAM_ANGLE
                and not any(wall.clipline(origin, target) for wall in self.level.platforms))

    def draw_explorer(self, surface: pygame.Surface) -> None:
        x, y = self.player.rect.x - self.camera(), self.player.rect.y
        stride = (self.frame // 8) % 2
        pygame.draw.rect(surface, (79, 63, 48), (x - 2, y + 8, 4, 9))
        pygame.draw.rect(surface, (182, 145, 79), (x + 1, y + 8, 8, 8))
        pygame.draw.rect(surface, (224, 178, 127), (x + 2, y + 3, 7, 5))
        pygame.draw.rect(surface, (100, 81, 49), (x, y + 1, 10, 3))
        pygame.draw.rect(surface, (149, 123, 70), (x + 2, y, 6, 2))
        pygame.draw.rect(surface, CREAM, (x + (8 if self.player.facing > 0 else 0), y + 2, 2, 2))
        pygame.draw.rect(surface, (53, 66, 73), (x + 1, y + 16, 3, 4 - stride))
        pygame.draw.rect(surface, (53, 66, 73), (x + 6, y + 16, 3, 3 + stride))
        pygame.draw.rect(surface, (183, 191, 180),
                         (x + (9 if self.player.facing > 0 else -2), y + 10, 3, 3))

    def draw_darkness(self, surface: pygame.Surface, mouse: tuple[int, int]) -> None:
        if self.scene:
            return
        light = pygame.Surface((WIDTH, HEIGHT))
        ambient = 0 if self.level_index in (1, 2, 5) else 190 if self.level_index == 4 else 100
        light.fill((ambient,) * 3)
        origin = (self.player.rect.centerx - self.camera(), self.player.rect.y + 5)
        if self.flashlight:
            angle = math.atan2(mouse[1] - origin[1], mouse[0] - origin[0])
            points = []
            world_origin = (origin[0] + self.camera(), origin[1])
            for ray in range(33):
                direction = angle - BEAM_ANGLE + ray * BEAM_ANGLE * 2 / 32
                end = (round(world_origin[0] + math.cos(direction) * BEAM_RANGE),
                       round(world_origin[1] + math.sin(direction) * BEAM_RANGE))
                nearest = end
                distance = math.dist(world_origin, end)
                for wall in self.level.platforms:
                    clipped = wall.clipline(world_origin, end)
                    if clipped and math.dist(world_origin, clipped[0]) < distance:
                        nearest = clipped[0]
                        distance = math.dist(world_origin, nearest)
                points.append((nearest[0] - self.camera(), nearest[1]))
            beam = pygame.Surface((WIDTH, HEIGHT))
            beam.fill((0, 0, 0))
            for ray in range(32):
                offset = (ray + 0.5) / 16 - 1
                brightness = round(255 * (1 - offset ** 2))
                pygame.draw.polygon(beam, (brightness,) * 3,
                                    [origin, points[ray], points[ray + 1]])
            falloff = pygame.Surface((WIDTH, HEIGHT))
            falloff.fill((0, 0, 0))
            falloff.blit(self.beam_gradient, (origin[0] - BEAM_RANGE, origin[1] - BEAM_RANGE))
            beam.blit(falloff, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
            light.blit(beam, (0, 0), special_flags=pygame.BLEND_RGB_MAX)
        light.blit(self.glow_gradient, (origin[0] - GLOW_RADIUS, origin[1] - GLOW_RADIUS),
                   special_flags=pygame.BLEND_RGB_MAX)
        surface.blit(light, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    def draw(self, surface: pygame.Surface, font: pygame.font.Font,
             mouse: tuple[int, int]) -> None:
        camera = self.camera()
        surface.fill((37, 44, 59) if self.level_index == 0 else (30, 39, 43))
        for x in range(-camera % 48 - 48, WIDTH, 48):
            if self.level_index == 0:
                pygame.draw.rect(surface, (24, 30, 43), (x, 48 + (x // 48 % 3) * 12, 36, 120))
                for y in (68, 90, 112):
                    pygame.draw.rect(surface, (62, 63, 54), (x + 8, y, 4, 6))
            else:
                for y in range(40, HEIGHT, 16):
                    pygame.draw.rect(surface, (44, 52, 52), (x, y, 46, 14), 1)
        if self.level.water_y is not None:
            y = self.level.water_y
            pygame.draw.rect(surface, (180, 62, 28) if self.level.lava else (31, 77, 65),
                             (0, y, WIDTH, HEIGHT - y))
            for x in range(0, WIDTH, 16):
                pygame.draw.line(surface, (248, 178, 57) if self.level.lava else (79, 117, 89),
                                 (x, y + (self.frame // 15 + x // 16) % 3), (x + 9, y + 1))
        if self.level_index in (2, 3):
            for world_x in range(70, self.level.width, 150):
                x = world_x - camera
                pygame.draw.rect(surface, (59, 52, 65), (x, 48, 44, 92))
                pygame.draw.ellipse(surface, (80, 70, 82), (x, 36, 44, 28), 3)
                for y in (68, 90, 112):
                    pygame.draw.line(surface, (117, 94, 72), (x + 4, y), (x + 39, y), 2)
                    for book in range(5):
                        pygame.draw.rect(surface, (84 + book * 9, 69, 70 + book * 5),
                                         (x + 5 + book * 7, y - 12, 5, 11))
                pygame.draw.rect(surface, (134, 110, 62), (x + 54, 84, 2, 20))
                pygame.draw.circle(surface, (229, 170, 67), (x + 55, 81), 3)
        if self.level_index == 4:
            for world_x in range(260, self.level.width, 150):
                x = world_x - camera
                pygame.draw.rect(surface, (87, 106, 111), (x, 38, 12, 112))
                pygame.draw.rect(surface, (166, 179, 157), (x - 37, 48, 86, 4))
                pygame.draw.rect(surface, (37, 61, 70), (x + 20, 67, 88, 20))
                surface.blit(font.render("LAST TRAIN  ->", True, CREAM), (x + 25, 73))
                pygame.draw.rect(surface, (90, 83, 73), (x + 30, 129, 50, 6))
                pygame.draw.line(surface, (90, 83, 73), (x + 35, 135), (x + 35, 150), 2)
            for y in range(0, 75, 8):
                pygame.draw.line(surface, (155, 145, 113), (20 - camera, y), (43 - camera, y))
            pygame.draw.line(surface, (180, 155, 83), (220 - camera, 149), (1300 - camera, 149), 2)
        for platform in self.level.platforms:
            rect = platform.move(-camera, 0)
            pygame.draw.rect(surface, (80, 81, 76), rect)
            pygame.draw.line(surface, (127, 124, 101), rect.topleft, (rect.right - 1, rect.top), 2)
            for x in range(rect.left + 12, rect.right, 22):
                pygame.draw.line(surface, (47, 50, 49), (x, rect.top + 3), (x - 4, rect.top + 9))
        for hazard in self.level.hazards:
            rect = hazard.move(-camera, 0)
            for x in range(rect.left, rect.right, 4):
                pygame.draw.polygon(surface, (187, 151, 127),
                                    [(x, rect.bottom), (x + 2, rect.top), (x + 4, rect.bottom)])
        exit_rect = self.level.exit.move(-camera, 0)
        if self.level_index == 0 or (self.level_index == 3 and self.friend is not None):
            pygame.draw.ellipse(surface, (20, 24, 26), exit_rect)
            if self.scene == "manhole":
                for y in range(151, HEIGHT, 5):
                    pygame.draw.line(surface, (141, 122, 80),
                                     (exit_rect.x + 7, y), (exit_rect.right - 7, y))
        elif self.level_index != 4:
            pygame.draw.rect(surface, (124, 112, 77), exit_rect, 2)
        if self.level.control_door is not None:
            rect = self.level.control_door.move(-camera, 0)
            pygame.draw.rect(surface, (40, 53, 57), rect)
            pygame.draw.rect(surface, (116, 172, 147), rect, 2)
            surface.blit(font.render("CONTROL", True, CREAM), (rect.x - 8, rect.y - 9))
            pygame.draw.circle(surface, CREAM, (rect.right - 5, rect.centery), 1)
        if self.level.button is not None:
            rect = self.level.button.move(-camera, 0)
            pygame.draw.rect(surface, (108, 112, 107), (rect.centerx - 2, rect.bottom, 4, 150 - rect.bottom))
            pygame.draw.rect(surface, (108, 112, 107), rect.inflate(8, 8))
            pygame.draw.rect(surface, (106, 189, 131) if self.button_pressed else (220, 87, 77), rect)
            surface.blit(font.render("E / CLICK", True, CREAM), (rect.x - 10, rect.y - 16))
        if self.level_index == 5:
            for world_x in (100, 340, 580, 780):
                x = world_x - camera
                pygame.draw.rect(surface, (65, 74, 80), (x, 57, 38, 42), 2)
                pygame.draw.rect(surface, (49, 107, 93), (x + 5, 63, 28, 18))
                pygame.draw.line(surface, (115, 181, 137), (x + 8, 75), (x + 26, 69), 1)
                pygame.draw.line(surface, (97, 79, 70), (x + 19, 99), (x + 19, 118), 2)
            if self.button_pressed and self.level.button is not None:
                color = (217, 79, 71) if self.frame // 15 % 2 else (97, 44, 43)
                pygame.draw.circle(surface, color, (self.level.button.x - camera, 45), 4)
        for closet in self.level.closets:
            rect = closet.move(-camera, 0)
            pygame.draw.rect(surface, (74, 51, 42), rect)
            pygame.draw.rect(surface, (137, 100, 69), rect, 2)
            pygame.draw.line(surface, (35, 28, 31), (rect.centerx, rect.top + 2),
                             (rect.centerx, rect.bottom - 2))
            pygame.draw.circle(surface, CREAM, (rect.centerx - 3, rect.centery), 1)
            if self.player.hidden and rect.centerx == self.player.rect.centerx - camera:
                surface.blit(font.render("HIDDEN", True, CREAM), (rect.x - 4, rect.y - 9))
        if self.level.lever is not None:
            rect = self.level.lever.move(-camera, 0)
            if self.lever_unlocked:
                pygame.draw.rect(surface, (16, 22, 25), (rect.x - 4, 147, 22, 9))
                pygame.draw.rect(surface, (95, 94, 81), (rect.x, rect.bottom - 5, 14, 5))
                end = (rect.right, rect.top + 5) if self.friend is not None else rect.topleft
                pygame.draw.line(surface, (176, 146, 83), (rect.centerx, rect.bottom - 5), end, 3)
            else:
                pygame.draw.rect(surface, (137, 112, 76), (rect.x - 4, 148, 22, 3), 1)
                surface.blit(font.render("LOCKED", True, CREAM), (rect.x - 7, 136))
        if self.level.cage is not None and self.friend is None:
            rect = self.level.cage.move(-camera, 0)
            if self.scene == "cage_drop":
                rect.y += round(75 * min(1, self.scene_frame / 110))
            pygame.draw.line(surface, (134, 133, 126), (rect.centerx, 20), (rect.centerx, rect.top))
            draw_friend(surface, rect.x + 10, rect.bottom - 20)
            pygame.draw.rect(surface, (160, 155, 133), rect, 2)
            for x in range(rect.x + 5, rect.right, 5):
                pygame.draw.line(surface, (160, 155, 133), (x, rect.top), (x, rect.bottom))
        if self.level.manuscript is not None and not self.has_manuscript:
            rect = self.level.manuscript.move(-camera, 0)
            pygame.draw.rect(surface, CREAM, rect)
            for y in range(rect.top + 3, rect.bottom - 2, 3):
                pygame.draw.line(surface, (113, 84, 57), (rect.x + 3, y), (rect.right - 3, y))
        for ghost in self.ghosts:
            rect = ghost.rect.move(-camera, 0)
            color = ((111, 119, 139) if ghost.sleep_time else (230, 215, 151)
                     if ghost.stun_time else (217, 137, 126) if ghost.alert else (155, 185, 183))
            pygame.draw.ellipse(surface, color, rect)
            pygame.draw.rect(surface, color, (rect.x, rect.centery, 14, 9))
            for x in (rect.x + 4, rect.x + 9):
                pygame.draw.rect(surface, INK, (x, rect.y + 7, 2, 3))
            if ghost.alert:
                pygame.draw.rect(surface, (224, 157, 96),
                                 (rect.x, rect.y - 5, round(14 * ghost.alert / 45), 2))
            state = "ZZZ" if ghost.sleep_time else "STUN" if ghost.stun_time else "CHASE" if ghost.chasing else ""
            surface.blit(font.render(f"{state} {3 - ghost.stuns_used}", True, CREAM),
                         (rect.x - 2, rect.y - 12))
        if self.friend is not None and self.scene != "train":
            draw_friend(surface, self.friend.rect.x - camera, self.friend.rect.y)
        if not self.player.hidden and self.scene != "train":
            self.draw_explorer(surface)
        if self.scene == "manhole":
            x = self.player.rect.centerx - camera
            for offset in (-16, 10):
                draw_spirit(surface, x + offset, 150 + self.scene_frame // 6)
                pygame.draw.line(surface, (155, 181, 188), (x + offset + 7, 151),
                                 (x, self.player.rect.centery), 2)
        if self.scene == "sewer_flight":
            x = round(25 + (self.level.exit.x - 25) * min(1, self.scene_frame / 240)) - camera
            descent = min(1, max(0, (self.scene_frame - 240) / 90))
            y = round(60 + descent * 68 + math.sin(self.scene_frame / 18) * 5 * (1 - descent))
            if self.scene_frame < 330:
                draw_friend(surface, x, y)
                draw_spirit(surface, x - 17, y - 8)
                draw_spirit(surface, x + 14, y - 8)
                pygame.draw.line(surface, CREAM, (x, y + 8), (x - 9, y))
            if self.scene_frame >= 240:
                pygame.draw.rect(surface, CREAM, exit_rect, 2)
        if self.level_index == 4:
            departure = round(max(0, self.scene_frame - 80) * 1.2) if self.scene == "train" else 0
            x = self.level.exit.x - camera + departure
            pygame.draw.rect(surface, (85, 109, 121), (x - 30, 105, 190, 45))
            for window in range(5):
                pygame.draw.rect(surface, (203, 206, 166), (x - 24 + window * 35, 113, 25, 20))
            pygame.draw.rect(surface, (33, 47, 57), (x + 6, 112, 18, 38))
            pygame.draw.line(surface, (188, 172, 122), (x - 30, 146), (x + 160, 146), 2)
            if self.scene == "train":
                boarding = min(1, self.scene_frame / 60)
                player_x = round((1 - boarding) * (self.player.rect.x - camera) + boarding * (x + 8))
                friend_x = self.friend.rect.x - camera if self.friend is not None else player_x - 20
                friend_x = round((1 - boarding) * friend_x + boarding * (x + 15))
                draw_friend(surface, friend_x, 130)
                pygame.draw.rect(surface, (184, 146, 76), (player_x, 130, 10, 20))
                if self.scene_frame >= 60:
                    panel = round(9 * min(1, (self.scene_frame - 60) / 20))
                    pygame.draw.rect(surface, (135, 153, 148), (x + 6, 112, panel, 38))
                    pygame.draw.rect(surface, (135, 153, 148), (x + 24 - panel, 112, panel, 38))
                    if panel == 9:
                        pygame.draw.rect(surface, (203, 206, 166), (x + 9, 116, 12, 12))
                        pygame.draw.line(surface, (61, 76, 81), (x + 15, 112), (x + 15, 150))
        self.draw_darkness(surface, mouse)
        if self.scene:
            focus = (self.player.rect.centerx - camera, min(140, self.player.rect.centery))
            if self.scene == "sewer_flight":
                focus = (round(25 + (self.level.exit.x - 25)
                               * min(1, self.scene_frame / 240)) - camera,
                         round(75 + 55 * min(1, max(0, (self.scene_frame - 240) / 90))))
            elif self.scene == "rescue_preview":
                focus = (160, 100)
            elif self.scene == "cage_drop":
                focus = (160, 60 + round(75 * min(1, self.scene_frame / 110)))
            elif self.scene == "station_drop":
                focus = (65, 80)
            strength = 0.15 if self.scene == "rescue_preview" else 0.7
            zoom(surface, focus, 1 + strength * min(1, self.scene_frame / 90))
            draw_story_overlay(surface, font, self.scene, self.scene_frame)
            return
        pygame.draw.rect(surface, INK, (0, 0, WIDTH, 31))
        chapter = "SIDE ROOM" if self.level_index == 5 else f"{self.level_index + 1}/5"
        surface.blit(font.render(f"{chapter}  {self.level.name}", True, CREAM), (7, 4))
        objective = ("E: CLIMB DOWN THE MANHOLE", "E: ENTER THE ARCHIVE",
                     "E: CLOSET / MANUSCRIPT   CLICK: STUN",
                     "GHOSTS CHASING! RIGHT: SUBWAY SHAFT" if self.friend is not None else
                     "E: LEVER / LOWER CAGE" if self.lever_unlocked else "E: CONTROL DOOR / UNLOCK LEVER",
                     f"LAST TRAIN: {math.ceil(self.train_time / FPS)}s  SHIFT: SPRINT ->",
                     "ALARM! RETURN LEFT TO THE DOOR!" if self.button_pressed else
                     "SNEAK RIGHT. E / CLICK: BUTTON")[self.level_index]
        surface.blit(font.render(objective, True, (165, 182, 174)), (7, 17))
        pygame.draw.rect(surface, INK, (0, 166, WIDTH, 14))
        status = "F: LIGHT " + ("ON" if self.flashlight else "OFF")
        controls = "A/D MOVE  SHIFT SPRINT" if self.level_index == 4 else "A/D MOVE  SPACE x2 JUMP"
        surface.blit(font.render(f"{controls}  {status}", True, CREAM), (5, 169))
        if self.message_time:
            pygame.draw.rect(surface, INK, (0, 34, WIDTH, 14))
            surface.blit(font.render(self.message, True, CREAM), (5, 37))
        if self.flashlight_prompt:
            pygame.draw.rect(surface, INK, (22, 53, 276, 36))
            pygame.draw.rect(surface, CREAM, (22, 53, 276, 36), 1)
            surface.blit(font.render("IT'S TOO DARK DOWN HERE.", True, CREAM), (34, 61))
            surface.blit(font.render("PRESS F TO TURN ON YOUR FLASHLIGHT.", True, CREAM), (34, 74))
        if self.completed:
            pygame.draw.rect(surface, INK, (29, 61, 262, 60))
            for y, text in ((72, "THE LOST MANUSCRIPT"),
                            (88, "YOU AND YOUR FRIEND ESCAPED!"), (104, "R: PLAY AGAIN    ESC: QUIT")):
                label = font.render(text, True, CREAM)
                surface.blit(label, ((WIDTH - label.get_width()) // 2, y))


def main() -> None:
    pygame.init()
    screen = pygame.display.set_mode((WIDTH * SCALE, HEIGHT * SCALE),
                                     pygame.FULLSCREEN | pygame.SCALED)
    pygame.display.set_caption("The Lost Manuscript")
    surface = pygame.Surface((WIDTH, HEIGHT))
    font = pygame.font.Font(None, 12)
    clock = pygame.time.Clock()
    game = Game()
    soundtrack = Soundtrack()
    running = True
    while running:
        clock.tick(FPS)
        events = pygame.event.get()
        for event in events:
            if event.type == pygame.QUIT or (
                    event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                running = False
        mouse = pygame.mouse.get_pos()
        aim = (mouse[0] // SCALE, mouse[1] // SCALE)
        game.update(pygame.key.get_pressed(), events, aim)
        soundtrack.update(game.level_index, game.scene)
        game.draw(surface, font, aim)
        pygame.transform.scale(surface, screen.get_size(), screen)
        pygame.display.flip()
    pygame.quit()


if __name__ == "__main__":
    main()
