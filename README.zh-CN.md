# Mini_pi_plus_ws：高擎 Mini Hi / Mini Pi 机器人端接入工作空间

[English](README.md) | 简体中文

把高擎（Hightorque）Mini Hi / Mini Pi 人形机器人接入 [WonderMeet](https://github.com/YiXiaoZY/wondermeet) 总控平台的机器人端工作空间：
上报遥测，接收平台控制指令，并与机器人自带的手柄遥控**安全共存**。

- 环境：ROS1 Noetic · catkin · Python · paho-mqtt
- 机器人的步态底座（`sim2real_master`）由厂商系统启动，本工作空间**不改动底座**，只在它之上加遥测和控制链路

## 系统结构

```text
                      MQTT（签名指令 / 遥测）
  WonderMeet 平台 <──────────────────────────> robot_mqtt_bridge（遥测，1Hz）
                  <──────────────────────────> control_bridge（控制桥）
                                                     │ /cmd_vel_web
                                                     v
               手柄 /joy_teleop ── /cmd_vel_teleop ──> cmd_vel_mux（仲裁器） ──> /cmd_vel、/joy_msg ──> sim2real 步态底座
```

`cmd_vel_mux` 是 `/cmd_vel` 和 `/joy_msg` 的**唯一写入者**，在平台指令和手柄之间仲裁，避免两路控制同时下发。

## 功能包

| 包 | 作用 |
|---|---|
| `robot_mqtt_ws` | 遥测桥：上报在线状态、运行状态，以及电量、电压、电流、电池温度 |
| `robot_control_bridge` | 控制桥 `control_bridge.py`：校验签名、处理 move / state / stop 等指令、看门狗、状态上报；仲裁器 `cmd_vel_mux.py`；组合键检测 `joy_combo.py`；协议定义 `control_protocol.py` |
| `robot_footstep_sound` | 行走步声：前进/后退/左移/右移/左转/右转时每走一步播放一次「吱」（`paplay`），只订阅 `/cmd_vel` 和状态话题，随控制链路启动，`footstep_sound:=false` 关闭；步距、音量见 `config/footstep_sound.yaml` |
| `robot_bringup` | 启动包：一条命令拉起遥测、仲裁器和控制桥，附带自检、停止、打包、移植预检脚本和 systemd 服务 |

## 控制通道的安全设计

- **签名校验**：平台指令必须带有效签名，否则丢弃
- **看门狗**：800ms 内没有新的运动指令，自动零速（独立线程 20Hz 输出）
- **stop 无条件优先**：stop 立即生效，签发时间早于它的旧 move 指令一律丢弃
- **断连零速**：与平台断开时立即输出零速，不等重连
- **动作前先零速**：执行姿态切换或动作前先清零速度，确保没有残留运动
- **控制权仲裁**：平台和手柄不会同时写 `/cmd_vel`；动作结束后立即把控制权交还手柄
- **干跑模式**：`dry_run:=true` 时只验签、不驱动电机，便于联调

## 已实现的指令

- `move`：前后、左右移动和转向
- `state`：站立、解锁、上锁、下蹲等姿态切换
- `stop`：停止
- 群控原地转向（`turn_left` / `turn_right`）：配合平台的多机同步控制，详见 [`docs/group_turn.md`](robot_control_bridge/docs/group_turn.md)
- 预设舞蹈动作 `dance-1` 和手柄组合键触发，详见 [`docs/dance1.md`](robot_control_bridge/docs/dance1.md)

## 快速开始

**前置条件：**

1. 步态底座已由系统启动（`/sim2real_master_node`、`/joy_teleop` 在线）
2. 已按 [`deployment.md`](robot_control_bridge/docs/deployment.md) 修改 `joy.yaml` 的两个话题名（`/cmd_vel_teleop`、`/joy_msg_teleop`）
3. 共享密钥已放在 `~/.config/wondermeet/bridge_token`（权限 600，至少 32 个字符，**不要提交到仓库**）

**编译与启动：**

```bash
source /opt/ros/noetic/setup.bash
catkin_make --only-pkg-with-deps robot_control_bridge
source devel/setup.bash
source ~/sim2real/install/setup.bash
export ROS_PACKAGE_PATH=$ROS_PACKAGE_PATH:$(pwd)/src   # 必须放在 sim2real 之后

roslaunch robot_bringup robot_bringup.launch
```

**常用变体：**

```bash
roslaunch robot_bringup robot_bringup.launch base:=true          # 底座没有自动启动时，由本 launch 拉起
roslaunch robot_bringup robot_bringup.launch dry_run:=true       # 只验签，不动电机
roslaunch robot_bringup robot_bringup.launch telemetry:=false    # 只起控制，不起遥测
```

**自检和停止：**

```bash
robot_bringup/tools/bringup_check.sh 10    # 10 秒后逐项检查节点、话题、零速和状态
robot_bringup/tools/stop_all.sh            # 只停控制链路，保留步态底座
```

## 文档

| 文档 | 内容 |
|---|---|
| [`startup.md`](robot_control_bridge/docs/startup.md) | 从开机到平台可接管的冷启动教程 |
| [`deployment.md`](robot_control_bridge/docs/deployment.md) | 部署步骤 |
| [`robot_bringup/docs/README.md`](robot_bringup/docs/README.md) | 启动包参数说明 |
| [`robot_bringup/docs/porting.md`](robot_bringup/docs/porting.md) | 移植到其他机器人 |
| [`v1_connectivity_report.md`](robot_control_bridge/docs/v1_connectivity_report.md) | 联调记录 |

## 测试

```bash
cd robot_control_bridge
python3 -m pytest test/          # 协议、动作、群控转向、状态兜底等单元测试
python3 tools/fake_platform.py   # 模拟平台下发指令，无需真实平台即可联调
```

## 注意

首次上机调试时请保证周围 2 米内无人无物，物理急停在手边，电量高于 30%。
