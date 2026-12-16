import datetime
import unittest
from unittest.mock import DEFAULT, Mock, patch

import main


class FadeTests(unittest.TestCase):
    start = datetime.datetime(2026, 12, 16, 23)

    def test_short_session_and_disabled_fades(self):
        for minutes, ratio in [(120, 0.5), (180, 0.5), (480, 1)]:
            stop = self.start + datetime.timedelta(minutes=minutes)
            self.assertIsNone(main.fade_schedule(self.start, stop, ratio, 90, 90, 60))

    def test_invalid_options(self):
        stop = self.start + datetime.timedelta(hours=8)
        for options in [(1.1, 90, 90, 60), (0.5, -1, 90, 60),
                        (0.5, 90, 0, 60), (0.5, 90, 90, 0), (0.5, 90, 1, 61)]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                main.fade_schedule(self.start, stop, *options)

    def test_custom_timing(self):
        stop = self.start + datetime.timedelta(hours=4)
        self.assertEqual(main.fade_schedule(self.start, stop, 0.7, 30, 45, 10),
                         (self.start + datetime.timedelta(minutes=30),
                          stop - datetime.timedelta(minutes=45)))

    def test_overnight_playback(self):
        now = self.start
        volumes = {}
        noise, alarm, extra = Mock(), Mock(), Mock()
        noise.set_volume.side_effect = lambda value: volumes.update({now: value})
        alarm.get_length.return_value = extra.get_length.return_value = 1

        def sleep(seconds):
            nonlocal now
            now += datetime.timedelta(seconds=seconds)

        with (patch.object(main, "datetime", wraps=datetime) as clock,
              patch.object(main.time, "sleep", sleep),
              patch.object(main, "prepare_sounds", return_value=(noise, alarm, extra)),
              patch.object(main, "stop_all") as stop,
              patch("builtins.print")):
            clock.datetime.now.side_effect = lambda: now
            clock.datetime.strptime = datetime.datetime.strptime
            clock.datetime.combine = datetime.datetime.combine
            events = []
            stop.side_effect = lambda: events.append(now)
            alarm.play.side_effect = lambda: events.append(now) or DEFAULT
            main.main(0.4, 0.6, 1, "noise", "alarm", "extra", "07:28", "07:30")

        day = datetime.datetime(2026, 12, 17)
        down = day + datetime.timedelta(minutes=30)
        up = day + datetime.timedelta(hours=5, minutes=58)
        self.assertEqual(min(volumes), down)
        self.assertAlmostEqual(volumes[down + datetime.timedelta(seconds=15)], 0.370710678)
        self.assertEqual(volumes[down + datetime.timedelta(minutes=1)], 0.2)
        self.assertEqual(volumes[up], 0.2)
        self.assertEqual(volumes[up + datetime.timedelta(minutes=1)], 0.4)
        self.assertEqual(events, [day.replace(hour=7, minute=28), day.replace(hour=7, minute=30)])
        alarm.set_volume.assert_not_called()
        extra.set_volume.assert_not_called()
