from dataclasses import dataclass
import math

import pygame


GRAVITY = 0.24
JUMP_SPEED = -5.2
WALK_SPEED = 1.8
PATROL_FRAMES = 600
SLEEP_FRAMES = 240
STUN_FRAMES = 180
SPRINT_SPEED = 3.2
TRAIN_FRAMES = 720


@dataclass
class Level:
    name: str
    width: int
    platforms: list[pygame.Rect]
    hazards: list[pygame.Rect]
    spawn: tuple[int, int]
    exit: pygame.Rect
    patrols: list[tuple[int, int]]
    manuscript: pygame.Rect | None = None
    water_y: int | None = None
    closets: tuple[pygame.Rect, ...] = ()
    lever: pygame.Rect | None = None
    cage: pygame.Rect | None = None
    bridge: pygame.Rect | None = None
    lava: bool = False
    control_door: pygame.Rect | None = None
    button: pygame.Rect | None = None


def create_levels() -> list[Level]:
    ruins = [
        (0, 150, 120, 30), (205, 102, 42, 78),
        (330, 142, 36, 38), (470, 88, 44, 92),
        (600, 132, 32, 48), (730, 80, 42, 100),
        (865, 125, 34, 55), (995, 96, 38, 84),
        (1120, 144, 32, 36), (1250, 88, 44, 92),
        (1380, 128, 36, 52), (1510, 150, 190, 30),
    ]
    sewer = [
        (0, 150, 110, 30), (205, 90, 32, 10),
        (330, 132, 28, 10), (455, 76, 36, 10),
        (590, 120, 30, 10), (725, 88, 28, 10),
        (850, 140, 34, 10), (985, 82, 30, 10),
        (1120, 124, 28, 10), (1255, 72, 36, 10),
        (1390, 116, 30, 10), (1525, 90, 28, 10),
        (1660, 150, 160, 30),
    ]
    archive = [
        pygame.Rect(0, 150, 1060, 30),
        pygame.Rect(220, 112, 24, 38),
        pygame.Rect(460, 105, 24, 45),
        pygame.Rect(710, 112, 24, 38),
    ]
    return [
        Level("THE RUINED STREETS", 1700, [pygame.Rect(p) for p in ruins],
              [pygame.Rect(90, 144, 12, 6), pygame.Rect(488, 82, 6, 6),
               pygame.Rect(1268, 82, 6, 6), pygame.Rect(1570, 144, 16, 6)],
              (25, 130), pygame.Rect(1640, 144, 26, 8), []),
        Level("BENEATH THE CITY", 1820, [pygame.Rect(p) for p in sewer],
              [pygame.Rect(490, 35, 12, 12), pygame.Rect(1060, 35, 12, 12),
               pygame.Rect(1720, 144, 12, 6)],
              (25, 130), pygame.Rect(1770, 122, 20, 28), [],
              water_y=162),
        Level("THE GHOST PALACE", 1060, archive, [], (25, 130),
              pygame.Rect(16, 122, 20, 28),
              [(270, 420), (510, 670), (775, 940)],
              manuscript=pygame.Rect(1008, 136, 12, 14),
              closets=tuple(pygame.Rect(x, 118, 20, 32) for x in (170, 390, 620, 900))),
        Level("THE LAVA PRISON", 1680,
              [pygame.Rect(0, 150, 840, 30), pygame.Rect(930, 150, 70, 30),
               pygame.Rect(230, 110, 24, 40), pygame.Rect(490, 105, 24, 45),
               pygame.Rect(1090, 112, 38, 12), pygame.Rect(1225, 140, 34, 12),
               pygame.Rect(1360, 90, 40, 12), pygame.Rect(1490, 150, 190, 30)],
              [], (25, 130), pygame.Rect(1630, 140, 30, 10),
              [(280, 440), (550, 720)], water_y=162,
              closets=tuple(pygame.Rect(x, 118, 20, 32) for x in (180, 410, 670)),
              lever=pygame.Rect(780, 130, 12, 20),
              cage=pygame.Rect(860, 45, 30, 30),
              bridge=pygame.Rect(840, 150, 90, 8), lava=True,
              control_door=pygame.Rect(735, 122, 20, 28)),
        Level("THE LAST TRAIN", 1300,
              [pygame.Rect(0, 75, 90, 12), pygame.Rect(90, 105, 65, 12),
               pygame.Rect(155, 130, 65, 12), pygame.Rect(220, 150, 1080, 30)],
              [], (25, 10), pygame.Rect(1210, 122, 50, 28),
              [(-130, -50), (-230, -150)]),
        Level("THE LEVER CONTROL ROOM", 900,
              [pygame.Rect(0, 150, 900, 30), pygame.Rect(220, 112, 24, 38),
               pygame.Rect(460, 105, 24, 45)],
              [], (25, 130), pygame.Rect(20, 122, 20, 28),
              [(270, 410), (510, 680)],
              closets=tuple(pygame.Rect(x, 118, 20, 32) for x in (170, 390, 620)),
              button=pygame.Rect(820, 120, 12, 12)),
    ]


class Explorer:
    def __init__(self, spawn: tuple[int, int]):
        self.rect = pygame.Rect(*spawn, 10, 20)
        self.vel_y = 0.0
        self.on_ground = True
        self.jumps = 0
        self.facing = 1
        self.hidden = False

    def step(self, dx: float, jump: bool, level: Level) -> None:
        if jump and self.jumps < 2:
            # Walking off a ledge consumes the ground jump.
            self.jumps = max(self.jumps, 0 if self.on_ground else 1) + 1
            self.vel_y = JUMP_SPEED
            self.on_ground = False
        if dx:
            self.facing = 1 if dx > 0 else -1
        self.rect.x += round(dx)
        self.rect.x = max(0, min(level.width - self.rect.width, self.rect.x))
        for index in self.rect.collidelistall(level.platforms):
            platform = level.platforms[index]
            if dx > 0:
                self.rect.right = platform.left
            elif dx < 0:
                self.rect.left = platform.right
        previous_top, previous_bottom = self.rect.top, self.rect.bottom
        self.vel_y += GRAVITY
        self.rect.y += round(self.vel_y)
        self.on_ground = False
        overlaps = [
            p for p in level.platforms
            if self.rect.right > p.left and self.rect.left < p.right
        ]
        if self.vel_y > 0:
            crossed = [p.top for p in overlaps
                       if previous_bottom <= p.top <= self.rect.bottom]
            if crossed:
                self.rect.bottom = min(crossed)
                self.vel_y = 0
                self.on_ground = True
                self.jumps = 0
        elif self.vel_y < 0:
            crossed = [p.bottom for p in overlaps
                       if self.rect.top <= p.bottom <= previous_top]
            if crossed:
                self.rect.top = max(crossed)
                self.vel_y = 0


class Ghost:
    def __init__(self, bounds: tuple[int, int]):
        self.left, self.right = bounds
        self.x = float(self.left)
        self.y = 128.0
        self.facing = 1
        self.alert = 0
        self.patrol_time = 0
        self.sleep_time = 0
        self.stun_time = 0
        self.stuns_used = 0
        self.chasing = False
        self.target = (self.x, self.y)

    @property
    def rect(self) -> pygame.Rect:
        return pygame.Rect(round(self.x), round(self.y), 14, 22)

    def can_see(self, player: Explorer, walls: list[pygame.Rect]) -> bool:
        if player.hidden or self.sleep_time or self.stun_time:
            return False
        origin = self.rect.center
        target = player.rect.center
        dx, dy = target[0] - origin[0], target[1] - origin[1]
        if math.hypot(dx, dy) > 110 or dx * self.facing <= 0:
            return False
        if abs(dy) > abs(dx) * 0.75:
            return False
        return not any(wall.clipline(origin, target) for wall in walls)

    def stun(self) -> bool:
        if self.stuns_used >= 3 or self.stun_time or self.sleep_time:
            return False
        self.stuns_used += 1
        self.stun_time = STUN_FRAMES
        self.alert = 0
        return True

    def begin_chase(self, player: Explorer) -> None:
        self.chasing = True
        self.sleep_time = 0
        self.alert = 40
        self.target = player.rect.center

    def update(self, player: Explorer, level: Level, sneaking: bool) -> bool:
        if self.stun_time:
            self.stun_time -= 1
            return False
        if self.chasing:
            # The alarmed ghosts follow running noise, even outside their vision.
            if not player.hidden and (not sneaking or self.can_see(player, level.platforms)):
                self.target = player.rect.center
            dx = self.target[0] - self.rect.centerx
            dy = self.target[1] - self.rect.centery
            distance = math.hypot(dx, dy)
            if distance:
                speed = min(2.4, distance)
                self.x += dx / distance * speed
                self.y += dy / distance * speed
                if dx:
                    self.facing = 1 if dx > 0 else -1
            return not player.hidden and self.rect.colliderect(player.rect)
        if self.sleep_time:
            self.sleep_time -= 1
            self.alert = 0
            return False
        self.patrol_time += 1
        if self.patrol_time >= PATROL_FRAMES:
            self.patrol_time = 0
            self.sleep_time = SLEEP_FRAMES
            self.alert = 0
            return False
        visible = self.can_see(player, level.platforms)
        self.alert = max(0, min(45, self.alert + (1 if sneaking else 3)
                               if visible else self.alert - 2))
        self.x += self.facing * 0.6
        if self.x >= self.right:
            self.x, self.facing = float(self.right), -1
        elif self.x <= self.left:
            self.x, self.facing = float(self.left), 1
        return self.alert >= 45 or (not player.hidden and self.rect.colliderect(player.rect))
