---
description: "机器人学知识目录：覆盖 SE(3) 位姿、运动学、动力学、接触力学、状态估计、卡尔曼滤波、定位、因子图与滑窗优化、数据飞轮、人形机器人部署判据与论文复现成本，按依赖顺序排列，每篇含一句话结论、可运行代码与常见问题"
---

# 机器人炼金术

> **把数学、机械、代码和物理，炼成会动的东西。**

本专栏每周更新：一条线从旋转矩阵讲到全身控制，把机器人学的硬核基础讲透；一条线追踪人形机器人与具身智能最前沿，用可核查的数据拆解行业真相。

## 学习路径

按依赖顺序阅读效果最佳。每个概念都回链前置文章，形成完整知识树。

## 已更新

| 期数 | 标题 | 类型 |
|---|---|---|
| 01 | [机器人的"位置"到底是什么：从旋转矩阵到 SE(3)](01-se3-pose-representation.md) | 理论 |
| 02 | [2026 年的人形机器人：从"演示视频"到"工时账单"](02-humanoid-2026-state.md) | 前沿 |
| 03 | [为什么机器人还不会帮你叠衣服](03-why-robots-cannot-fold-clothes.md) | 爆款加更 |
| 04 | [雅可比：机器人每秒都在做的"单位换算"](04-jacobian-velocity-translator.md) | 理论 |
| 05 | [2026 机器人大脑之战：VLA 三条路线](05-robot-brain-race-vla.md) | 前沿 |
| 06 | [灵巧手为什么这么难](06-dexterous-hand-why-hard.md) | 爆款 |
| 07 | [正运动学：从 DH 参数到乘积指数（PoE）公式](07-forward-kinematics-dh-poe.md) | 理论 |
| 08 | [逆运动学：数值迭代、阻尼最小二乘与冗余自由度](08-inverse-kinematics-dls.md) | 理论 |
| 09 | [强化学习做人形运动控制：从仿真到真机的 gap 清单](09-rl-humanoid-sim2real.md) | 前沿 |
| 10 | [刚体动力学：牛顿-欧拉递推（RNEA）到底在递推什么](10-rigid-body-dynamics-rnea.md) | 理论 |
| 11 | [世界模型进机器人：预测未来，还是换个说法做规划](11-world-model-for-robots.md) | 前沿 |
| 12 | [为什么机器人被推一下就倒，而你不会](12-why-robots-fall-when-pushed.md) | 爆款加更 |
| 13 | [接触力学入门：摩擦锥、互补条件，以及腿式机器人为什么会抖](13-contact-mechanics-friction-cone.md) | 理论 |
| 14 | [复现一篇机器人论文，真实成本是多少](14-cost-of-reproducing-a-paper.md) | 前沿 |
| 15 | [机器人为什么闭着眼走两步就歪：从 IMU 漂移说起](15-why-robots-drift-without-vision.md) | 爆款加更 |
| 16 | [卡尔曼滤波的几何解释：它不是公式，是高斯分布的搬运](16-kalman-filter-geometry.md) | 理论 |
| 17 | [人形机器人「部署」到底看什么：从演示视频到工时账单](17-what-deployment-really-means.md) | 前沿 |
| 18 | [你家的扫地机器人，可能比人形机器人更懂「我在哪」](18-why-roomba-knows-where-it-is.md) | 爆款加更 |
| 19 | [因子图与滑窗优化：VIO/SLAM 为什么最终都收敛到这张图](19-factor-graph-and-sliding-window.md) | 理论 |
| 20 | [数据飞轮的数学：为什么「再采 10 倍数据」有时只是浪费](20-data-flywheel-math.md) | 前沿 |
| 21 | [机器人为什么必须「边走边忘」](21-why-robots-must-forget.md) | 爆款加更 |
| 22 | [全身控制 WBC：十几个任务和一个方程，怎么在 1 毫秒里算出折中动作](22-wbc-constraint-stacking.md) | 理论 |
| 23 | [VLA 一次吐多少步动作：一张算力与陈旧的延迟账单](23-vla-action-tokens-latency.md) | 前沿 |
| 24 | [看得见却抓不准：手眼标定里那 0.7°，怎么变成 5 毫米](24-hand-eye-calibration-error.md) | 爆款加更 |

## 订阅

进阶配方（完整推导、边界代码、**完整可用代码**）见：**[CSDN 完整内容专栏](https://blog.csdn.net/2301_81238088/category_13220213.html)**。
