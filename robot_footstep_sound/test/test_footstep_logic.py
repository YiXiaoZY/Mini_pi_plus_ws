#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""footstep_logic 纯函数单测（不依赖 ROS）。

运行：cd robot_footstep_sound && python3 -m pytest test/
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))

import footstep_logic as logic  # noqa: E402


def run(clock, moving_fn, until, dt=0.02):
    """按 dt 推进时间，返回所有响声的时刻。"""
    beeps, t = [], 0.0
    while t <= until + 1e-9:
        if clock.update(t, moving_fn(t)):
            beeps.append(round(t, 3))
        t += dt
    return beeps


class IsMovingTest(unittest.TestCase):
    def test_each_direction_triggers(self):
        for v in [(0.35, 0, 0), (-0.35, 0, 0), (0, 0.45, 0), (0, -0.45, 0),
                  (0, 0, 1.2), (0, 0, -1.2)]:
            self.assertTrue(logic.is_moving(*v, min_linear=0.05, min_angular=0.1), v)

    def test_zero_and_noise_do_not_trigger(self):
        self.assertFalse(logic.is_moving(0, 0, 0, 0.05, 0.1))
        self.assertFalse(logic.is_moving(0.01, -0.02, 0.05, 0.05, 0.1))


class WalkingStateTest(unittest.TestCase):
    def test_state_info_running(self):
        self.assertTrue(logic.walking_state_ok("running", None, None, 3.0))

    def test_state_info_standing_overrides_fsm(self):
        # state_info 权威：站立/锁定时即使 fsm 是 EXEC_* 也不响
        self.assertFalse(logic.walking_state_ok("standing", 5, 0.1, 3.0))
        self.assertFalse(logic.walking_state_ok("sitting", 5, 0.1, 3.0))

    def test_fsm_fallback_when_state_unknown(self):
        for state in (None, "", "init"):
            self.assertTrue(logic.walking_state_ok(state, 6, 0.5, 3.0))
            self.assertFalse(logic.walking_state_ok(state, 8, 0.5, 3.0))
            self.assertFalse(logic.walking_state_ok(state, 6, 5.0, 3.0))
            self.assertFalse(logic.walking_state_ok(state, None, None, 3.0))


class StepClockTest(unittest.TestCase):
    def test_first_step_immediate_then_periodic(self):
        clock = logic.StepClock(0.35, 0.25)
        beeps = run(clock, lambda t: 0.1 <= t < 1.2, 2.0)
        self.assertEqual(beeps[0], 0.1)
        gaps = [round(b - a, 2) for a, b in zip(beeps, beeps[1:])]
        for gap in gaps:
            self.assertAlmostEqual(gap, 0.36, delta=0.02)
        # 1.2 s 停下后不再响
        self.assertTrue(all(b < 1.2 + 0.25 + 0.02 for b in beeps))

    def test_silent_when_not_moving(self):
        self.assertEqual(run(logic.StepClock(0.35, 0.25), lambda t: False, 3.0), [])

    def test_short_zero_crossing_keeps_rhythm(self):
        clock = logic.StepClock(0.35, 0.25)
        # 0.5–0.6 s 短暂过零（换方向），不应重新起步立刻多响一声
        beeps = run(clock, lambda t: not (0.5 <= t < 0.6), 1.5)
        gaps = [round(b - a, 2) for a, b in zip(beeps, beeps[1:])]
        self.assertTrue(all(g >= 0.34 for g in gaps), gaps)

    def test_restart_after_stop_is_immediate(self):
        clock = logic.StepClock(0.35, 0.25)
        beeps = run(clock, lambda t: t < 0.5 or t >= 1.5, 1.6)
        self.assertIn(1.5, beeps)

    def test_no_burst_after_scheduling_stall(self):
        clock = logic.StepClock(0.35, 0.25)
        self.assertTrue(clock.update(0.0, True))
        # 调度卡了 2 s：只响一声，不补发积压的步
        self.assertTrue(clock.update(2.0, True))
        self.assertFalse(clock.update(2.02, True))

    def test_bad_interval(self):
        with self.assertRaises(ValueError):
            logic.StepClock(0, 0.25)


class VolumeTest(unittest.TestCase):
    def test_paplay_volume(self):
        self.assertEqual(logic.paplay_volume(100), 65536)
        self.assertEqual(logic.paplay_volume(50), 32768)
        self.assertEqual(logic.paplay_volume(150), 65536)
        self.assertEqual(logic.paplay_volume(-5), 0)


if __name__ == "__main__":
    unittest.main()
