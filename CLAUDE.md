# CLAUDE.md

Mini_pi_plus_ws 是高擎（Hightorque）Mini Hi / Mini Pi 人形机器人接入 WonderMeet 平台的**机器人端**
catkin 工作空间：只读遥测桥 + 独立控制桥 + 速度仲裁器。平台端代码在 WonderMeet 仓库
（`backend/app/control/capabilities.py` 是动作/状态白名单的权威来源，`docs/robot-control-channel.md`
是控制协议）。用户文档见 `README.zh-CN.md`（中文）和 `README.md`（英文），改动时两份同步，回复用户时用中文。

- 环境：Ubuntu 20.04 aarch64（lubancat / RK3588）、ROS1 Noetic、Python 3、paho-mqtt 1.6.1
- 本仓库根目录 = 机器人上的 `~/robot_mqtt_ws/src`（catkin 的 src 目录，顶层 `CMakeLists.txt` 是 catkin toplevel）

## 目录

- `robot_mqtt_ws/` — 遥测桥，**ROS 包名是 `robot_mqtt_bridge`**（目录名与包名不同）。
  `scripts/robot_mqtt_bridge.py` 订阅 `/fsm_state`、电池话题、`/diagnostics`、`/sim2real_state_info`，
  1 Hz 签名发到 `wondermeet/robot/<device>/state`，schema `wondermeet.hightorque.v1`。配置 `config/hightorque.yaml`。
- `robot_control_bridge/` — 控制链路：
  - `scripts/control_bridge.py` — 订阅 `wondermeet/robot/<device>/control`，验签、会话、TTL、看门狗，
    写 `/cmd_vel_web`、`/joy_msg_web`，状态心跳 `/control_bridge/status`。
  - `scripts/control_protocol.py` — 纯函数协议层（无 ROS 依赖）：动作/状态白名单、校验、方向映射、dance-1 组合键与舞毕判定。
  - `scripts/cmd_vel_mux.py` — `/cmd_vel`、`/joy_msg` 的**唯一写入者**，仲裁手柄（`*_teleop`）与平台（`*_web`）。
  - `scripts/joy_combo.py` — 手柄组合键检测（lt+rt+十字键上 触发 dance-1）。
  - `config/control_bridge.yaml` — 设备号、Broker、速度、TTL、动作参数。
  - `test/` — 纯函数单测；`tools/` — 假平台、连通性检查、MQTT 监视、方向/舞蹈冒烟测试、停栈脚本。
  - `docs/` — `startup.md` 冷启动、`deployment.md` 部署、`dance1.md`、`group_turn.md`、`v1_plan.md`、联调记录。
- `robot_footstep_sound/` — 行走步声：`scripts/footstep_sound.py` 订阅 `/cmd_vel`（mux 最终输出）、
  `/sim2real_state_info`、`/fsm_state`，机器人处于行走策略且有平移/转向速度时，每 `step_interval_s` 用 `paplay`
  播一次 `sounds/squeak_step_a.wav`；纯逻辑在 `footstep_logic.py`（有单测）。只订阅不发布。
  由 `control.launch` 带起（`footstep_sound:=false` 关闭）。音效素材与授权见仓库根 `data/SOURCES.md`。
  机器人默认声卡 es8388（PulseAudio 默认 sink），厂商动作音乐也走它。
- `robot_bringup/` — 总启动：`launch/robot_bringup.launch`（`base`/`telemetry`/`control`/`dry_run` 参数），
  `control.launch` 用 `scripts/wait_for_base.sh` 等底座就绪再起 mux→bridge；`systemd/` 两个 user unit；
  `tools/` 自检、停止、打包、移植预检；`docs/porting.md` 移植说明。

## 机器人现场（hightorque@192.168.1.134，已配置免密 SSH）

2026-12-16 核对的现状：

- 设备编号 `HT-004`，型号 `Mini Hi_Plus`（平台 `brands/hightorque.py` 已有此型号别名），机型配置 `pi_plus-S-12L8A0G2H0W`。
- 机器人上的 git 仓库在 `~/robot_mqtt_ws/src`，remote 为本仓库 `git@github.com:YiXiaoZY/Mini_pi_plus_ws.git`（机器人可直接 SSH 访问 GitHub），
  2026-12-17 已同步到 `main`。旧仓库 `robot_mqtt_ws` 的历史保留在本地分支 `backup/robot_mqtt_ws-a1b0588`（代码与现在相同）。
- 编译产物 `~/robot_mqtt_ws/{build,devel}`（catkin_make）。
- 步态底座：厂商 `~/sim2real`（版本 `motion-rknn-2.2.1-20260714`，包 `sim2real_master`/`sim2real`/`robot_driver`），
  由桌面自启 `~/.config/autostart/Pi_plus_start.desktop` → `~/sim2real/sim2real.sh` → `roslaunch sim2real_master pi_plus_rknn.launch`（gnome-terminal）。
  **本仓库不改底座**。唯一的厂商侧改动：`~/sim2real/install/share/sim2real_master/launch/joy_teleop.launch`（src 下同名文件也改了）
  里加了 `/cmd_vel→/cmd_vel_teleop`、`/joy_msg→/joy_msg_teleop` 两条 remap，备份 `joy_teleop.launch.bak-20261216`。
  升级/重装 sim2real 会覆盖这个改动，届时 mux 拿不到手柄输入、手柄会与平台同时写 `/cmd_vel`。
- 动作/策略库：`~/action_library/{policy,waypoint}`（dance-1 = 厂商策略 `byd_bb`）。
- systemd **user** 服务（`systemctl --user`）：`robot-telemetry.service`（遥测，`Restart=always`，负责拉起 rosmaster）
  与 `robot-control-bridge.service`（`control.launch dry_run:=false`，`Restart=on-failure` 最多 3 次/5 分钟），均 enabled 且在运行；
  `robot-control.service` 是厂商遗留（conda `robot_control` 环境的 `robot_main.py`），disabled，不要动。
- 日志：`~/logs/robot-telemetry.log`、`~/logs/robot-control.log`。
- 密钥：`~/.config/wondermeet/bridge_token`（600，≥32 字符；env `WONDERMEET_BRIDGE_TOKEN` 优先）。平台侧对应 `WONDERMEET_HIGHTORQUE_BRIDGE_TOKEN`。
- ROS：`ROS_MASTER_URI=http://127.0.0.1:11311`；机上同时有 `/opt/ros/foxy`，但本工作空间只用 noetic。
- Broker `192.168.1.128:1883`（WonderMeet 开发机）。`source_ip` 在 `hightorque.yaml` 里写死为 `192.168.1.134`。

## 常用命令

```bash
# 本地（Windows 开发机，无 ROS）：协议层纯函数单测
cd robot_control_bridge && ../../wondermeet/.venv-win/Scripts/python.exe -m pytest test -q   # 或机器人上 python3 -m pytest test/

# 机器人上
source /opt/ros/noetic/setup.bash
cd ~/robot_mqtt_ws && catkin_make && source devel/setup.bash
source ~/sim2real/install/setup.bash
export ROS_PACKAGE_PATH=$ROS_PACKAGE_PATH:~/robot_mqtt_ws/src   # 必须在 source sim2real 之后
systemctl --user status robot-telemetry robot-control-bridge
tail -f ~/logs/robot-control.log
robot_bringup/tools/bringup_check.sh 10      # 自检
robot_bringup/tools/stop_all.sh              # 只停控制链路，保留底座
```

## 规则

- **默认只读**：连机器人时先只读查看；重启服务、改 `config/*.yaml`（设备号、Broker、速度）、改厂商 sim2real 文件、
  `git pull`/推送机器人上的仓库，都要先征得用户同意。控制服务重启会中断平台接管，机器人可能处于站立状态。
- **遥测桥只读**：`robot_mqtt_bridge` 只订阅状态话题、只发 MQTT state，绝不发布任何运动/控制话题；控制只走 `robot_control_bridge`。
- **mux 唯一写入**：只有 `cmd_vel_mux` 写 `/cmd_vel`、`/joy_msg`；新代码写 `*_web` 话题，不要直接写底座话题。
- **白名单与平台一致**：状态 `stand/unlock/lock/crouch`、动作 `dance-1`、群控只接受 `turn_left/turn_right`。
  新增动作先在平台 `capabilities.py` 登记，再改 `control_protocol.py` 的 `ACTION_IDS`，不要只在机器人侧加。
- **安全行为不得削弱**：验签失败丢弃、move TTL 800 ms 看门狗、`stop` 无条件优先、MQTT 断连立即零速、动作/状态切换前先零速、
  控制节点 `respawn=false`。首次部署或改动控制逻辑后先 `dry_run:=true` 联调。
- **密钥**只放 `~/.config/wondermeet/bridge_token` 或环境变量，不写进源码、YAML、launch 参数、日志、MQTT 报文，也不在终端输出里打印。
- 健康/状态映射只用实机核对过的字段；`/bms_error` 默认不订阅（int8 误报 -77），含义不确定的保持原样或 `unknown`。
- 改 `control_protocol.py` 后跑 `test/`；它是纯函数，可在 Windows 上直接测。
- 仓库里误提交了 `robot_mqtt_ws/scripts/robot_mqtt_bridge.py.dsh-remote-edit-*.tmp`（远程编辑器临时文件），可清理。
