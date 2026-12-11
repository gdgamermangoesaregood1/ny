from pathlib import Path
import warnings

import pygame
from pygame import mixer


TRACK = Path(__file__).with_name(
    "NandinAnubis feat. Hatsune Miku - Portal To The Other Side (Official Track).mp3"
)
LEVEL_CUES = {0: 18.0, 1: 32.0, 2: 73.0}


class Soundtrack:
    def __init__(self) -> None:
        self.level_index: int | None = None
        self.loaded = False
        self.disabled = False

    def update(self, level_index: int, scene: str | None) -> None:
        if self.disabled:
            return
        try:
            if scene == "intro":
                if self.loaded and self.level_index is not None:
                    mixer.music.stop()
                self.level_index = None
                return
            if level_index == self.level_index:
                return
            cue = LEVEL_CUES.get(level_index)
            if cue is not None:
                if not self.loaded:
                    if mixer.get_init() is None:
                        mixer.init()
                    mixer.music.load(str(TRACK))
                    mixer.music.set_volume(0.55)
                    self.loaded = True
                mixer.music.play(loops=-1, start=cue)
            self.level_index = level_index
        except (pygame.error, OSError) as error:
            self.disabled = True
            warnings.warn(f"Background music unavailable: {error}", RuntimeWarning, stacklevel=2)
