#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""行走步声的纯逻辑（无 ROS 依赖，便于单测）。

判定"正在行走"：
  1. /cmd_vel（cmd_vel_mux 的最终输出，手柄和平台都经过它）的 vx/vy/wz 任一超过阈值；
  2. 机器人处于行走策略：/sim2real_state_info.state == "running"；
     state_info 静默或只有 "init" 占位时，用 /fsm_state 的 EXEC_* 模式兜底。
满足时按固定步距触发步声：开始行走立即响一声，之后每 step_interval_s 响一声。
"""

# 厂商只在启动时播一次的占位态，不算已知状态（与控制桥一致）
UNKNOWN_STATES = frozenset(("", "init"))
# /fsm_state 中视为"执行行走策略"的模式：EXEC_DEFAULT / EXEC_CUSTOM / EXEC_REMOTE
FSM_EXECUTING_CODES = frozenset((5, 6, 7))


def is_moving(vx, vy, wz, min_linear, min_angular):
    """速度指令是否算"在走"：前后/左右平移或原地转向任一超过阈值。"""
    return abs(vx) >= min_linear or abs(vy) >= min_linear or abs(wz) >= min_angular


def walking_state_ok(state, fsm_code, fsm_age_s, fsm_timeout_s):
    """机器人是否处于行走策略。

    state: /sim2real_state_info.state（None 表示还没收到过）
    fsm_code / fsm_age_s: 最近一次 /fsm_state 的值和距今秒数
    """
    state = (state or "").strip()
    if state not in UNKNOWN_STATES:
        return state == "running"
    if fsm_code is None or fsm_age_s is None:
        return False
    if fsm_timeout_s > 0 and fsm_age_s > fsm_timeout_s:
        return False
    return int(fsm_code) in FSM_EXECUTING_CODES


class StepClock(object):
    """按步距产生"该响一声了"的事件。

    update(now, moving) 每个控制周期调用一次，返回 True 时播放一次步声。
    - 从静止变为行走：立即返回 True（第一步马上响）。
    - 持续行走：每 interval 秒返回一次 True；周期调用被耽误时不补发积压的步。
    - 停止：moving 为 False 超过 stop_grace 秒后停止计步（短暂过零不会打断节奏）。
    """

    def __init__(self, interval, stop_grace):
        if interval <= 0:
            raise ValueError("interval must be > 0")
        self.interval = float(interval)
        self.stop_grace = max(0.0, float(stop_grace))
        self.active = False
        self.next_at = None
        self.last_moving_at = None

    def update(self, now, moving):
        if moving:
            self.last_moving_at = now
            if not self.active:
                self.active = True
                self.next_at = now
        elif self.active and now - self.last_moving_at > self.stop_grace:
            self.active = False
            self.next_at = None

        if not self.active or now < self.next_at:
            return False
        self.next_at += self.interval
        if self.next_at <= now:
            # 落后超过一个步距（调度卡顿）时重新对齐，不连响补步
            self.next_at = now + self.interval
        return True


def paplay_volume(percent):
    """0–100 的音量百分比 → paplay --volume 的取值（65536 = 100%）。"""
    percent = max(0.0, min(100.0, float(percent)))
    return int(round(65536 * percent / 100.0))
