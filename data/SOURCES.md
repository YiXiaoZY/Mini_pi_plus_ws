# 行走音效：响笛吱吱鞋

用于机器人行走（前后、左右平移、左右转）时播放。2026-12-17 选定：4 号 + 5 号两种响笛「吱」声左右脚交替混合。

## 成品（WAV，44.1 kHz，单声道，16 bit，峰值 -1 dBFS）

| 文件 | 说明 |
|---|---|
| `squeak_walk_loop.wav` | 1.4 s 无缝循环：A、B、A、B 四步，每 0.35 s 一步（约 2.9 步/秒）。行走期间循环播放 |
| `squeak_walk_loop_fast.wav` | 1.0 s 无缝循环：同上，每 0.25 s 一步（4 步/秒），更密更热闹 |
| `squeak_step_a.wav` | 单步「吱」A（来自 4 号），0.28 s，已去头部静音并归一化 |
| `squeak_step_b.wav` | 单步「吱」B（来自 5 号），0.45 s，已去头部静音并归一化 |

循环文件是环形混音生成的（末尾溢出部分叠回开头），首尾样本连续，循环播放没有断点。
单步文件留给「按步触发」的实现：每走一步交替播 A/B，步频可跟随实际速度变化。

## 素材来源（Pixabay Content License：可商用、可修改、无需署名；不得单独再分发未修改的原文件）

| 文件 | 原名 / 作者 | 来源 |
|---|---|---|
| `4_baby_squeak_toy_single.mp3` | Baby Squeak Toy 2 — floraphonic | https://pixabay.com/sound-effects/film-special-effects-baby-squeak-toy-2-183912/ |
| `5_squeaky_toy_single.mp3` | Squeaky Toy #1 — freesound_community | https://pixabay.com/sound-effects/household-squeaky-toy-1-6059/ |
