import pygame


SCENE_LENGTHS = {
    "intro": 600, "manhole": 180, "sewer_flight": 360,
    "rescue_preview": 240, "cage_drop": 180, "station_drop": 90,
    "train": 180, "ending": 720,
}


def draw_friend(surface: pygame.Surface, x: int, y: int) -> None:
    pygame.draw.ellipse(surface, (57, 64, 92), (x - 2, y - 1, 14, 13))
    pygame.draw.rect(surface, (212, 171, 129), (x + 2, y + 3, 6, 5))
    pygame.draw.rect(surface, (65, 74, 106), (x, y + 9, 10, 8))
    pygame.draw.rect(surface, (29, 34, 48), (x + 1, y + 17, 3, 3))
    pygame.draw.rect(surface, (29, 34, 48), (x + 6, y + 17, 3, 3))


def draw_spirit(surface: pygame.Surface, x: int, y: int) -> None:
    pygame.draw.ellipse(surface, (156, 184, 191), (x, y, 15, 22))
    pygame.draw.rect(surface, (24, 30, 43), (x + 4, y + 6, 2, 3))
    pygame.draw.rect(surface, (24, 30, 43), (x + 9, y + 6, 2, 3))


def zoom(surface: pygame.Surface, focus: tuple[int, int], factor: float) -> None:
    rect = pygame.Rect(0, 0, round(320 / factor), round(180 / factor))
    rect.center = focus
    rect.clamp_ip(surface.get_rect())
    image = surface.subsurface(rect).copy()
    pygame.transform.scale(image, surface.get_size(), surface)


def draw_ending(surface: pygame.Surface, font: pygame.font.Font, elapsed: int) -> str:
    if elapsed < 240:
        surface.fill((37, 47, 61))
        for x in (10, 115, 220):
            window = pygame.Rect(x, 40, 90, 53)
            pygame.draw.rect(surface, (111, 117, 132), window, 3)
            pygame.draw.rect(surface, (54, 66, 88), window.inflate(-6, -6))
            for building in range(4):
                bx = x + 4 + (building * 25 - elapsed // 3) % 80
                pygame.draw.rect(surface, (25, 34, 51), (bx, 64, 8, 24))
                pygame.draw.rect(surface, (199, 185, 120), (bx + 2, 68, 2, 3))
        pygame.draw.rect(surface, (85, 75, 82), (80, 125, 160, 18))
        pygame.draw.rect(surface, (58, 62, 67), (0, 145, 320, 35))
        draw_friend(surface, 177, 119)
        pygame.draw.rect(surface, (180, 144, 78), (132, 127, 10, 14))
        pygame.draw.rect(surface, (222, 178, 127), (133, 121, 8, 7))
        pygame.draw.rect(surface, (149, 123, 70), (130, 119, 14, 4))
        pygame.draw.rect(surface, (233, 217, 166), (155, 133, 11, 8))
        return ("FRIEND: I THOUGHT I WOULD NEVER SEE HOME AGAIN." if elapsed < 120 else
                "EXPLORER: WE GOT YOU AND THE MANUSCRIPT BACK.")
    arrival = min(1, (elapsed - 240) / 240)
    surface.fill((round(76 + arrival * 64), round(85 + arrival * 44), round(105 + arrival * 27)))
    pygame.draw.circle(surface, (241, 206, 135), (265, 65 - round(arrival * 16)), 16)
    for x in range(0, 320, 40):
        pygame.draw.rect(surface, (39, 49, 62), (x, 75 + x % 23, 33, 75))
        for y in (96, 116, 136):
            pygame.draw.rect(surface, (210, 189, 133), (x + 10, y, 4, 6))
    pygame.draw.rect(surface, (108, 102, 93), (0, 150, 320, 30))
    pygame.draw.rect(surface, (35, 48, 60), (8, 117, 78, 33))
    surface.blit(font.render("CITY STATION", True, (232, 219, 168)), (12, 124))
    walk = round(40 * arrival)
    draw_friend(surface, 143 + walk, 130)
    pygame.draw.rect(surface, (180, 144, 78), (116 + walk, 138, 10, 12))
    pygame.draw.rect(surface, (222, 178, 127), (117 + walk, 132, 8, 7))
    pygame.draw.rect(surface, (149, 123, 70), (114 + walk, 130, 14, 4))
    if elapsed >= 480:
        label = font.render("FRIEND RESCUED  /  MANUSCRIPT RECOVERED", True, (246, 227, 179))
        surface.blit(label, ((320 - label.get_width()) // 2, 35))
        pygame.draw.rect(surface, (233, 217, 166), (130 + walk, 139, 8, 6))
    return ("ANNOUNCER: CITY STATION. WELCOME HOME." if elapsed < 480 else
            "FRIEND: NEXT TIME, LET'S TAKE THE SUBWAY FIRST." if elapsed < 620 else
            "EXPLORER: NEXT TIME, NO GHOST PALACES.")


def draw_story_overlay(surface: pygame.Surface, font: pygame.font.Font,
                       scene: str, elapsed: int) -> None:
    progress = elapsed / SCENE_LENGTHS[scene]
    if scene == "ending":
        text = draw_ending(surface, font, elapsed)
    elif scene == "intro":
        surface.fill((31, 38, 54))
        for x in range(0, 320, 40):
            pygame.draw.rect(surface, (18, 23, 36), (x, 48 + x % 31, 33, 110))
            pygame.draw.rect(surface, (85, 78, 57), (x + 10, 70 + x % 31, 4, 8))
        pygame.draw.rect(surface, (71, 71, 70), (0, 150, 320, 30))
        draw_friend(surface, 177, 130)
        pygame.draw.rect(surface, (164, 133, 77), (124, 138, 10, 12))
        pygame.draw.rect(surface, (212, 174, 124), (125, 132, 8, 7))
        pygame.draw.rect(surface, (138, 111, 66), (122, 130, 14, 4))
        pygame.draw.rect(surface, (227, 214, 171), (164, 140, 10, 8))
        if elapsed < 180:
            text = "FRIEND: I FOUND THE LOST MANUSCRIPT."
        elif elapsed < 330:
            text = "EXPLORER: HAND IT OVER. WHAT WAS THAT?"
        else:
            rise = round((elapsed - 330) * 0.35)
            pygame.draw.rect(surface, (31, 38, 54), (160, 127, 35, 25))
            draw_friend(surface, 177 + rise // 3, 130 - rise)
            draw_spirit(surface, 160 + rise // 3, 120 - rise)
            draw_spirit(surface, 194 + rise // 3, 125 - rise)
            pygame.draw.rect(surface, (227, 214, 171), (172 + rise // 3, 138 - rise, 8, 6))
            text = "EXPLORER: THEY TOOK HIM! I HAVE TO FOLLOW!"
    else:
        text = {
            "manhole": "THE GHOSTS PULL YOU UNDER THE STREETS!",
            "sewer_flight": ("YOUR FRIEND IS CARRIED INTO THE GHOST PALACE."
                             if elapsed < 330 else "THE PALACE DOOR SLAMS SHUT."),
            "rescue_preview": "HE IS STILL ALIVE... ABOVE THE LAVA!",
            "cage_drop": "THE LEVER LOWERS THE CAGE TO THE SAFE LANDING.",
            "station_drop": "DROP TO THE PLATFORM! HOLD SHIFT TO SPRINT!",
            "train": "YOU MADE IT! THE DOORS CLOSE BEHIND YOU.",
        }[scene]
    pygame.draw.rect(surface, (8, 11, 19), (0, 0, 320, 22))
    bottom = 168 if scene == "rescue_preview" else 153
    pygame.draw.rect(surface, (8, 11, 19), (0, bottom, 320, 180 - bottom))
    label = font.render(text, True, (232, 219, 168))
    surface.blit(label, ((320 - label.get_width()) // 2, bottom + (2 if bottom == 168 else 6)))
    surface.blit(font.render("ENTER: SKIP SCENE", True, (149, 166, 172)), (7, 7))
    pygame.draw.rect(surface, (127, 143, 141), (0, 178, round(320 * progress), 2))
