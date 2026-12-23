# Mini_pi_plus_ws: robot-side workspace for Hightorque Mini Hi / Mini Pi

English | [简体中文](README.zh-CN.md)

Robot-side workspace that connects Hightorque Mini Hi / Mini Pi humanoid robots to the [WonderMeet](https://github.com/YiXiaoZY/wondermeet) control platform.
It reports telemetry, receives platform commands, and **coexists safely** with the robot's own gamepad control.

- Environment: ROS1 Noetic · catkin · Python · paho-mqtt
- The robot's gait base (`sim2real_master`) is started by the vendor system. This workspace **does not modify the base**; it only adds telemetry and a control path on top of it

## Architecture

```text
                      MQTT (signed commands / telemetry)
  WonderMeet      <──────────────────────────> robot_mqtt_bridge (telemetry, 1 Hz)
  platform        <──────────────────────────> control_bridge
                                                     │ /cmd_vel_web
                                                     v
            gamepad /joy_teleop ── /cmd_vel_teleop ──> cmd_vel_mux (arbiter) ──> /cmd_vel, /joy_msg ──> sim2real gait base
```

`cmd_vel_mux` is the **only writer** of `/cmd_vel` and `/joy_msg`. It arbitrates between platform commands and the gamepad so that the two never drive the robot at the same time.

## Packages

| Package | Purpose |
|---|---|
| `robot_mqtt_ws` | Telemetry bridge: reports online state, operating state, battery level, voltage, current and battery temperature |
| `robot_control_bridge` | Control bridge `control_bridge.py`: verifies signatures, handles move / state / stop and other commands, runs the watchdog and reports status. Also contains the arbiter `cmd_vel_mux.py`, the button-combo detector `joy_combo.py` and the protocol definition `control_protocol.py` |
| `robot_footstep_sound` | Footstep sound: plays one squeak per step (`paplay`) while moving forward / backward / left / right or turning. It only subscribes to `/cmd_vel` and status topics and starts with the control path; disable it with `footstep_sound:=false`. Step interval and volume are in `config/footstep_sound.yaml` |
| `robot_bringup` | Launch package: starts telemetry, the arbiter and the control bridge with one command. Includes self-check, stop, packaging and porting pre-check scripts, plus systemd services |

## Control channel safety

- **Signature check**: platform commands without a valid signature are dropped
- **Watchdog**: velocity goes to zero automatically if no new motion command arrives within 800 ms (a separate thread outputs at 20 Hz)
- **stop always wins**: stop takes effect immediately, and any older move command issued before it is dropped
- **Zero velocity on disconnect**: zero velocity is output as soon as the platform connection drops, without waiting for a reconnect
- **Zero velocity before actions**: velocity is cleared before a posture change or action so that no motion is left over
- **Control arbitration**: the platform and the gamepad never write `/cmd_vel` at the same time; control returns to the gamepad as soon as an action ends
- **Dry-run mode**: with `dry_run:=true`, commands are only verified and the motors are not driven, which helps integration testing

## Supported commands

- `move`: forward / backward, left / right and turning
- `state`: posture changes such as stand, unlock, lock and crouch
- `stop`: stop
- Group in-place turning (`turn_left` / `turn_right`): works with the platform's synchronized multi-robot control, see [`docs/group_turn.md`](robot_control_bridge/docs/group_turn.md)
- Preset dance action `dance-1` and gamepad combo trigger, see [`docs/dance1.md`](robot_control_bridge/docs/dance1.md)

## Quick start

**Prerequisites:**

1. The gait base has been started by the system (`/sim2real_master_node` and `/joy_teleop` are online)
2. The two topic names in `joy.yaml` have been changed as described in [`deployment.md`](robot_control_bridge/docs/deployment.md) (`/cmd_vel_teleop`, `/joy_msg_teleop`)
3. The shared key is stored in `~/.config/wondermeet/bridge_token` (mode 600, at least 32 characters, **never commit it to the repository**)

**Build and launch:**

```bash
source /opt/ros/noetic/setup.bash
catkin_make --only-pkg-with-deps robot_control_bridge
source devel/setup.bash
source ~/sim2real/install/setup.bash
export ROS_PACKAGE_PATH=$ROS_PACKAGE_PATH:$(pwd)/src   # must come after sim2real

roslaunch robot_bringup robot_bringup.launch
```

**Common variants:**

```bash
roslaunch robot_bringup robot_bringup.launch base:=true          # let this launch file start the base if it is not already running
roslaunch robot_bringup robot_bringup.launch dry_run:=true       # verify signatures only, no motor output
roslaunch robot_bringup robot_bringup.launch telemetry:=false    # control only, no telemetry
```

**Self-check and stop:**

```bash
robot_bringup/tools/bringup_check.sh 10    # after 10 s, check nodes, topics, zero velocity and state one by one
robot_bringup/tools/stop_all.sh            # stop the control path only, keep the gait base running
```

## Documentation

The detailed documents are in Chinese.

| Document | Contents |
|---|---|
| [`startup.md`](robot_control_bridge/docs/startup.md) | Cold-start tutorial, from power-on to platform takeover |
| [`deployment.md`](robot_control_bridge/docs/deployment.md) | Deployment steps |
| [`robot_bringup/docs/README.md`](robot_bringup/docs/README.md) | Launch package parameters |
| [`robot_bringup/docs/porting.md`](robot_bringup/docs/porting.md) | Porting to other robots |
| [`v1_connectivity_report.md`](robot_control_bridge/docs/v1_connectivity_report.md) | Integration test record |

## Tests

```bash
cd robot_control_bridge
python3 -m pytest test/          # unit tests: protocol, actions, group turning, state fallback, etc.
python3 tools/fake_platform.py   # simulate platform commands; no real platform needed
```

## Caution

For the first run on a real robot, keep a 2-meter radius clear of people and objects, keep the physical emergency stop within reach, and make sure the battery is above 30%.
