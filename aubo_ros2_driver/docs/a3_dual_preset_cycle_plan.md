# 双臂预设姿态循环计划

本文只描述后续实现，不包含已落地的双臂节点或 launch。右臂镜像姿态已经写入 `aubo_A3_R.srdf`。

## 目标

新增与 `a3_preset_cycle` 同序列的双臂循环：左右臂同时到 `zero`，然后按圈执行 `salute → handshake → zero`。左臂读 `aubo_A3_L.srdf`，右臂读 `aubo_A3_R.srdf`。

## 非目标

- 不把两臂合并进一份 URDF，不改 TCP 限速运动学里写死的 `flange` 链。
- 不改现有单臂 `a3_preset_cycle` 的默认行为。
- 不做双臂碰撞检测，也不把左右臂关节空间直线自动换成无碰路径。
- 不在本计划阶段上实机。

## 已有镜像定义

左右臂 URDF 的关节轴和限位相同。侧装关系由 RViz 显示坐标系说明：两臂基座 `+X` 向上、`+Z` 向外。身体矢状面对称对应每条臂基座的 XZ 平面反射。

零位时关节轴为：

| 关节 | 基座轴 | 镜像 |
| --- | --- | --- |
| `joint_link1` | `+Z` | 取反 |
| `joint_link2` | `-Y` | 保持 |
| `joint_link3` | `-X` | 取反 |
| `joint_link4` | `-Y` | 保持 |
| `joint_link5` | `-X` | 取反 |
| `joint_link6` | `-Y` | 保持 |
| `joint_link7` | `+Z` | 取反 |

因此右臂数值为：

| 姿态 | joint_link1 .. joint_link7 |
| --- | --- |
| `zero` | `0, 0, 0, 0, 0, 0, 0` |
| `salute` | `2.48, -0.75, 0.40, 1.39, 0, -0.04, 0.20` |
| `handshake` | `0.13, -0.27, 1.30, 1.96, -0.01, -0.55, 0.24` |

这三组都在 URDF 限位内。法兰位置与左臂关于 XZ 平面对称。工具坐标系的 X/Y 相对完整镜像相差绕法兰 Z 轴 180°。未采用数值逆解，因为完整姿态的解不唯一，而且零位的完整镜像不是全零。

## 现状约束

`a3_preset_cycle` 只接受 `robot_description` 名称为 `aubo_A3_L`，只连接一个 `joint_trajectory_controller/follow_joint_trajectory`，关节名是不带前缀的 `joint_link1` 至 `joint_link7`。

`aubo_control.launch.py` 的单臂实例共用 `/controller_manager`、`/joint_states`、`/robot_description` 和同一套节点名。文档要求切换左右臂前先停掉上一套 launch。两套原样同时启动会抢同名节点。

硬件接口一次只登录一个 `robot_name`。左臂是 `rob1` / RTDE `R1`，右臂是 `rob2` / RTDE `R2`。TCP 限速从名为 `flange` 的连杆向上找七个关节，两臂若放进同一个 URDF 且都叫 `flange`，现有限速会失效。

`controller_stopper`、`dashboard_client`、`io_and_status_controller`、`freedrive_mode_controller` 使用绝对名：`/controller_manager/*`、`/jsonrpc_service`、`/robot_manage/*`、`/io_control/state`、`/robot_config/state`。命名空间包不住这些绝对名。

## 建议实现

保留两套独立的单臂控制栈，用命名空间隔开，而不是做一条双臂硬件接口。

1. 给 `aubo_control.launch.py` 增加空默认的 `arm_namespace`。空值时节点名和话题与现在一致。
2. 把上面列出的绝对服务和话题改成相对名。节点在根命名空间时，解析结果仍是原来的绝对路径。
3. spawner 的 `--controller-manager` 改为相对的 `controller_manager`，并与控制节点放在同一命名空间。
4. 新增 `a3_dual_preset_cycle`。它复用 `a3_preset_cycle` 的定时、TCP 上界和动作等待，不改单臂可执行文件的参数默认值。
5. 默认连接：
   - 左：`/left/joint_trajectory_controller`，模型 `aubo_A3_L`，SRDF `aubo_A3_L.srdf`
   - 右：`/right/joint_trajectory_controller`，模型 `aubo_A3_R`，SRDF `aubo_A3_R.srdf`
6. 每臂用自己的 `robot_description` 建 TCP 运动学，并读取该臂轨迹控制器上的 `tcp_speed_limit_enabled` 与 `tcp_tool_offset_max_m`。任一侧未打开 TCP 限速则拒绝启动。

启动示例（实现后）：

```bash
ros2 launch aubo_ros2_driver aubo_control.launch.py \
  arm_namespace:=left aubo_type:=aubo_A3_L robot_name:=rob1 \
  robot_ip:=127.0.0.1 launch_rviz:=false
ros2 launch aubo_ros2_driver aubo_control.launch.py \
  arm_namespace:=right aubo_type:=aubo_A3_R robot_name:=rob2 \
  robot_ip:=127.0.0.1 launch_rviz:=false
ros2 run aubo_ros2_driver a3_dual_preset_cycle --ros-args -p cycles:=1
```

## 同步方式

每一段先等两臂都静止，再分别按现有五次多项式、关节限速、OTG 75% 余量和 1.8 m/s TCP 上界计算时长。两臂下发同一时长，取两者中较长的那个，并同时 `async_send_goal`。两臂都报告成功才进入下一段。`cycles:=0` 持续循环。Ctrl+C 对两侧都取消目标。任一侧失败或超时，取消另一侧并返回非零。

时长取最大值会让较短的一侧更慢，两臂仍同时开始、同时结束。不要让一侧跑完再动另一侧。

## 修改范围

实施时预计涉及：

- `aubo_control.launch.py`：命名空间参数和 spawner 目标
- `controller_stopper.cpp`、`dashboard_client_ros.cpp`
- `aubo_io_status_controller.cpp`、`freedrive_mode_controller.cpp` 中的绝对话题与服务
- 新可执行文件 `a3_dual_preset_cycle`，以及 `CMakeLists.txt`
- `docs/a3.md`、`docs/nodes.md` 的启动说明

不改 SRDF 数值，不改 `a3_preset_cycle.cpp` 的单臂判定。

## 验收

- 根命名空间下，现有 `a3_preset_cycle` 与 `aubo_control.launch.py` 的话题名保持不变。
- mock：两套 `use_fake_hardware:=true` 同时启动，`cycles:=1` 七段目标都成功（先同步到 `zero`，再三段乘一圈）。
- 日志能看出每段左右臂共用的时长，以及各自的 TCP 上界。
- 实机不在本计划的完成条件里。若以后实机试跑，先确认两套 SDK 登录和 RTDE `R1`/`R2` 可以并存，并确认敬礼、握手的关节直线不撞到另一臂或身体。

## 风险

- 两个硬件接口同时连接 `127.0.0.1` 时，RPC 或 RTDE 配置可能互相覆盖。实施前要用只读连接确认能同时收到 `R1` 与 `R2`。
- 关节空间直线只对单臂自碰撞沿用现有假设。双臂之间没有规划场景。
- 镜像后的工具轴有 180° 滚转差。若末端工具方向必须左右严格镜像，要另做姿态约束，不能直接使用当前 SRDF 数值。
