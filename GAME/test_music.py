import unittest
from types import SimpleNamespace

import pygame

from . import music


class SoundtrackTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.real_mixer = music.mixer
        music.mixer = SimpleNamespace(
            get_init=lambda: True,
            music=SimpleNamespace(
                load=lambda path: self.calls.append(("load", path)),
                set_volume=lambda volume: self.calls.append(("volume", volume)),
                play=lambda **kwargs: self.calls.append(("play", kwargs)),
                stop=lambda: self.calls.append(("stop",)),
            ),
        )

    def tearDown(self):
        music.mixer = self.real_mixer

    def plays(self):
        return [call[1] for call in self.calls if call[0] == "play"]

    def test_silent_intro_then_level_cues_and_uninterrupted_later_areas(self):
        soundtrack = music.Soundtrack()
        soundtrack.update(0, "intro")
        self.assertEqual(self.calls, [])
        for level, scene, seconds in ((0, None, 18.0), (1, "sewer_flight", 32.0),
                                      (2, None, 73.0)):
            soundtrack.update(level, scene)
            self.assertEqual(self.plays()[-1], {"loops": -1, "start": seconds})
            count = len(self.plays())
            soundtrack.update(level, None)
            self.assertEqual(len(self.plays()), count)
        for level, scene in ((3, "rescue_preview"), (5, None), (5, "lever_rise"),
                             (3, None), (3, "cage_drop"), (4, "station_drop"),
                             (4, "train"), (4, "ending")):
            soundtrack.update(level, scene)
        self.assertEqual(len(self.plays()), 3)
        self.assertEqual(sum(call[0] == "load" for call in self.calls), 1)
        self.assertNotIn(("stop",), self.calls)

    def test_restart_silences_intro_and_replays_first_cue_after_skip(self):
        soundtrack = music.Soundtrack()
        soundtrack.update(2, None)
        soundtrack.update(0, "intro")
        soundtrack.update(0, "intro")
        self.assertEqual(self.calls.count(("stop",)), 1)
        soundtrack.update(0, None)
        self.assertEqual(self.plays()[-1], {"loops": -1, "start": 18.0})
        self.assertEqual(len(self.plays()), 2)

    def test_audio_failure_warns_once_and_leaves_game_running(self):
        def fail_load(path):
            self.calls.append(("load", path))
            raise pygame.error("Cannot load audio")

        music.mixer.music.load = fail_load
        soundtrack = music.Soundtrack()
        with self.assertWarnsRegex(RuntimeWarning, "Background music unavailable"):
            soundtrack.update(0, None)
        soundtrack.update(1, None)
        self.assertTrue(soundtrack.disabled)
        self.assertEqual(sum(call[0] == "load" for call in self.calls), 1)
        self.assertEqual(self.plays(), [])


if __name__ == "__main__":
    unittest.main()
