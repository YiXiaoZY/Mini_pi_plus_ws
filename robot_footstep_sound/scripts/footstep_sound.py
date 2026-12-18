#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""机器人行走步声节点：每走一步播放一次音效。

只订阅（/cmd_vel、/fsm_state，可选 /sim2real_state_info），不发布任何话题，
不影响运动控制；播放通过 paplay（PulseAudio）或 aplay。
判定逻辑见 footstep_logic.py。

Mini Pi：底座没有 /sim2real_state_info（sim2real_msg 里也可能没有 StateInfo），
state_info_topic 置空即可，运行态只看 /fsm_state。
"""

import os
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rospy
from geometry_msgs.msg import Twist
from std_msgs.msg import Int32

import footstep_logic as logic


class FootstepSound(object):
    def __init__(self):
        self.enabled = bool(rospy.get_param("~enabled", True))
        sound = rospy.get_param("~sound_file", "")
        if not sound:
            here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            sound = os.path.join(here, "sounds", "squeak_step_a.wav")
        self.sound_file = os.path.expanduser(sound)
        self.player = rospy.get_param("~player", "paplay")
        self.volume = float(rospy.get_param("~volume_percent", 100.0))
        self.max_players = int(rospy.get_param("~max_concurrent", 2))

        self.min_linear = float(rospy.get_param("~min_linear", 0.05))
        self.min_angular = float(rospy.get_param("~min_angular", 0.10))
        self.cmd_timeout = float(rospy.get_param("~cmd_timeout_s", 0.5))
        self.fsm_timeout = float(rospy.get_param("~fsm_timeout_s", 3.0))
        self.require_running = bool(rospy.get_param("~require_running", True))
        self.clock = logic.StepClock(
            float(rospy.get_param("~step_interval_s", 0.35)),
            float(rospy.get_param("~stop_grace_s", 0.25)),
        )
        rate_hz = float(rospy.get_param("~update_hz", 50.0))

        self.lock = threading.Lock()
        self.twist = None
        self.twist_at = None
        self.state = None
        self.fsm_code = None
        self.fsm_at = None
        self.players = []
        self.last_gate = None

        if not os.path.isfile(self.sound_file):
            rospy.logerr("footstep sound: 音效文件不存在 %s，步声关闭", self.sound_file)
            self.enabled = False

        rospy.Subscriber(rospy.get_param("~cmd_vel_topic", "/cmd_vel"), Twist,
                         self._on_twist, queue_size=10)
        state_info_topic = rospy.get_param("~state_info_topic", "")
        if state_info_topic:
            try:
                from sim2real_msg.msg import StateInfo
            except ImportError:
                rospy.logwarn("footstep sound: sim2real_msg 没有 StateInfo，忽略 %s，只看 /fsm_state",
                              state_info_topic)
            else:
                rospy.Subscriber(state_info_topic, StateInfo, self._on_state_info, queue_size=10)
        rospy.Subscriber(rospy.get_param("~fsm_topic", "/fsm_state"), Int32,
                         self._on_fsm, queue_size=10)
        self.timer = rospy.Timer(rospy.Duration(1.0 / rate_hz), self._tick)
        rospy.loginfo(
            "footstep sound: enabled=%s file=%s player=%s volume=%.0f%% interval=%.2fs",
            self.enabled, self.sound_file, self.player, self.volume, self.clock.interval,
        )

    # ------------------------------------------------------------ callbacks
    def _on_twist(self, msg):
        with self.lock:
            self.twist = (msg.linear.x, msg.linear.y, msg.angular.z)
            self.twist_at = time.monotonic()

    def _on_state_info(self, msg):
        with self.lock:
            self.state = msg.state

    def _on_fsm(self, msg):
        with self.lock:
            self.fsm_code = int(msg.data)
            self.fsm_at = time.monotonic()

    # ----------------------------------------------------------------- loop
    def _moving(self, now):
        with self.lock:
            twist, twist_at = self.twist, self.twist_at
            state, fsm_code, fsm_at = self.state, self.fsm_code, self.fsm_at
        if twist is None or now - twist_at > self.cmd_timeout:
            return False
        if not logic.is_moving(twist[0], twist[1], twist[2],
                               self.min_linear, self.min_angular):
            return False
        if not self.require_running:
            return True
        gate = logic.walking_state_ok(
            state, fsm_code, now - fsm_at if fsm_at else None, self.fsm_timeout
        )
        if gate != self.last_gate:
            self.last_gate = gate
            if not gate:
                rospy.loginfo("footstep sound: 有速度指令但机器人不在行走策略 (state=%r fsm=%r)，不响",
                              state, fsm_code)
        return gate

    def _tick(self, _event):
        if not self.enabled:
            return
        now = time.monotonic()
        if self.clock.update(now, self._moving(now)):
            self._play()

    def _play(self):
        self.players = [p for p in self.players if p.poll() is None]
        if len(self.players) >= self.max_players:
            return
        if self.player == "paplay":
            cmd = ["paplay", "--volume=%d" % logic.paplay_volume(self.volume), self.sound_file]
        else:
            cmd = [self.player, "-q", self.sound_file]
        try:
            self.players.append(subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        except OSError as exc:
            rospy.logerr("footstep sound: 无法启动播放器 %s: %s，步声关闭", self.player, exc)
            self.enabled = False

    def shutdown(self):
        for proc in self.players:
            if proc.poll() is None:
                proc.terminate()


def main():
    rospy.init_node("footstep_sound")
    node = FootstepSound()
    rospy.on_shutdown(node.shutdown)
    rospy.spin()


if __name__ == "__main__":
    main()
