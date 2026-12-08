# 七轴机械臂基座 IMU 数据开放及浮动基座动力学适配优化

### 1. 需求背景

轮式折叠双七轴人形机器人在底盘移动、躯干折叠升降及双臂协同作业过程中，需要获取上半身实时姿态信息，并适应机械臂基座姿态及运动状态变化。

拟验证七轴机械臂基座姿态传感器能否通过 ARCS SDK 和 RTDE 向整机 Thor 控制器提供所需数据，为评估能否减少独立腰部 IMU 及通信线束提供依据。

### 2. 现状及竞品参考

#### 遨博接口与真机结果

ARCS 文档将 `RobotConfig::getGravity()` 定义为安装姿态的重力向量。基座装有姿态传感器时，接口从传感器读取数据。未配备时，接口返回用户设置值。[ARCS RobotConfig 接口文档](https://docs.aubo-robotics.cn/arcs_api/en/group__RobotConfig.html)

2026-12-07 在 Thor 上通过本地网络连接 `172.16.31.105`。RPC 仅枚举到 `rob1`，机型为六轴 `aubo_ES3`，仿真关闭，机器人为 `Running`，安全状态为 `Normal`。控制器版本为 `0.32.3-rc.18+2fdeca014`，客户端 SDK 版本为 `0.27.1-rc.4+b46f170`。测试使用只读查询和 RTDE 输出订阅，基座姿态未做受控变化。

| 验证项 | 真机结果 |
| --- | --- |
| RPC `30004`，`rob1.RobotConfig.getGravity` | 以约 50 Hz 连续查询 100 次，全部成功，返回值均为 `[-0.150556004264227, 0.254063254461667, -9.79554923178442]`。RPC 往返延迟 P50 为 1.27 ms，P95 为 1.57 ms。 |
| RTDE `30010`，基座重力向量与 IMU | 登录成功，协议版本为 1。通过 `getOutputMaps()` 枚举 742 个输出字段，未发现基座重力向量或基座 IMU 字段。`getGravity`、`gravity`、`R1_gravity`、`R1_actual_gravity` 和 `R1_base_imu` 均在 SDK 的配方检查阶段返回 `-1`。 |
| RTDE `30010`，关节重力矩 | 按 100 Hz 订阅 `timestamp`、`R1_actual_q`、`R1_actual_qd` 和 `R1_joint_gravity_torque`，收到 298 帧。按首末帧控制器时间戳计算约 100.0 Hz。重力矩为六个关节的量，RPC `getJointGravityTorques()` 也返回同类数据。输出菜单还列出了工具端加速度字段 `R1_actual_tool_accelerometer`。 |

该 ES3 和版本组合已确认 RPC 可读取安装重力向量，RTDE 可订阅关节重力矩。静态重复读取无法判定重力向量来自传感器还是配置，也无法测出传感器实际刷新频率。七轴双臂仍需验证左右臂读数、基座变姿时的动态响应、未使能状态以及 RTDE 基座 IMU 输出。

#### 天机 Marvin

- 支持机械臂重力方向参数配置（GravityX/Y/Z、GRV）。
- 支持浮动基座相关动力学配置及专用接口。
- 设置浮动基座模式下 IMU 硬件缺失检测机制，错误码为 `ARM_DYNA_FLOAT_NO_GYRO = 14`。
- 通过 `OnGetBuf(DCSS *ret)` 提供双臂统一实时状态反馈机制。

建议参考天机浮动基座动力学设计及传感器异常检测机制，完善遨博七轴机械臂在人形机器人动态基座场景下的适配能力。

### 3. 优化需求

#### P0 基座 IMU 数据开放

- 明确七轴基座姿态传感器硬件规格、安装位置及数据采集能力。
- 在目标七轴双臂设备上确认左右臂 `getGravity()` 的数据来源和更新机制，验证基座姿态变化时能否持续反馈，并测量数据刷新频率和延迟。
- 若硬件支持，开放三轴加速度、三轴角速度、姿态四元数及重力向量。
- 支持 SDK 查询及 RTDE 实时订阅。基座 IMU 数据的有效更新频率建议不低于 100 Hz。
- 提供采样时间戳、数据有效性状态、坐标系及单位说明。
- 支持控制器正常供电且机械臂未使能、静止及运动状态下的数据反馈。
- 支持左右机械臂独立读取及时间同步。

#### P1 浮动基座动力学适配

- 支持固定基座与动态基座应用场景配置。
- 评估基座姿态变化时的实时重力补偿机制。
- 评估底盘移动、折叠升降过程中的基座惯性运动补偿能力。
- 完善 IMU 数据异常、通信中断、传感器故障及数据超时检测机制。
- 明确动态基座条件下位置控制、力控、拖动示教、阻抗控制及碰撞检测的适用范围。

### 4. 预期目标

实现双七轴机械臂基座 IMU 数据复用，满足轮式折叠人形机器人躯干姿态监测、状态感知及后续全身运动控制开发需求，具备取消独立腰部 IMU 的条件。

### 5. 验收要求（建议）

- 在目标七轴双臂及对应控制器版本上，分别验证 SDK 查询和 RTDE 输出可获取左右臂基座 IMU 数据。记录基座静止、受控变姿和机械臂未使能时的结果。
- 核对 RTDE 接收频率和传感器采样时间戳。基座 IMU 有效更新频率以 100 Hz 为建议目标，具体结合硬件能力评估。
- 折叠升降过程中姿态数据连续、有效。
- 双臂基座 IMU 数据可进行统一坐标系转换及一致性校验。
- 传感器异常或数据中断时具有明确的状态反馈。
- 新增数据反馈功能不影响现有伺服控制周期及运动控制稳定性。
- 完成不同基座姿态下的重力补偿及力控适用性验证。

### 6. 参考资料

遨博 ARCS API：

[https://docs.aubo-robotics.cn/arcs_api/zh/group__RobotConfig.html#gabcbfda702cca8f0a891289954c678658](https://docs.aubo-robotics.cn/arcs_api/zh/group__RobotConfig.html#gabcbfda702cca8f0a891289954c678658)

遨博 RTDE 输出菜单

[RTDE Menu](https://developer.aubo-robotics.cn/en/guide_sdk/9_appendix/2_rtde_recipe.html)

天机 Marvin SDK：

[https://github.com/cynthia-you/TJ_FX_ROBOT_CONTRL_SDK/tree/master](https://github.com/cynthia-you/TJ_FX_ROBOT_CONTRL_SDK/tree/master)

天机 Marvin SDK 控制接口：

[https://raw.githubusercontent.com/cynthia-you/TJ_FX_ROBOT_CONTRL_SDK/master/contrlSDK100343/MarvinSDK.h](https://raw.githubusercontent.com/cynthia-you/TJ_FX_ROBOT_CONTRL_SDK/master/contrlSDK100343/MarvinSDK.h)

天机 Marvin SDK 浮动基座相关错误码参考：

[https://github.com/zhaowieyi111/TJ_SIM](https://github.com/zhaowieyi111/TJ_SIM)

天机 Marvin 双臂对外知识库：

[https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/XPwkYGxZV3vZ11axUrnpg0a2WAgozOKL](https://alidocs.dingtalk.com/i/p/WO4GjWeoDKJeQzDR/docs/XPwkYGxZV3vZ11axUrnpg0a2WAgozOKL)

天机官方技术文档：

[https://docs.gentorobotics.ai/zh-CN/](https://docs.gentorobotics.ai/zh-CN/)
