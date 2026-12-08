#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 13 篇《机械臂机械设计与装配》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  自由度选型：4/5/6 自由度能到达的空间与姿态能力
  实验 2  关节扭矩：同一个负载在不同姿态下，肩关节扭矩差多少
  实验 3  防倾覆：机械臂伸出后整体重心是否超出支撑面
  实验 4  舵机选型：扭矩余量与安全系数

只用 numpy / matplotlib。运行：
    python3 arm_demo.py          # 打印全部数字
    python3 arm_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

# ---- CJK 字体 ----
_FONT = None
for _p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
           "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"]:
    try:
        _FONT = font_manager.FontProperties(fname=_p)
        break
    except Exception:
        pass
if _FONT is None:
    try:
        _FONT = font_manager.FontProperties(family="Noto Sans CJK SC")
    except Exception:
        _FONT = font_manager.FontProperties()

plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "dejavusans"
if _FONT is not None:
    plt.rcParams["font.family"] = _FONT.get_name()

BLUE, RED, GREEN, ORANGE, PURPLE = "#2563eb", "#dc2626", "#059669", "#ea580c", "#7c3aed"
FIGDIR = os.path.join(os.path.dirname(__file__), "..", "figs")
G = 9.81


def exp1():
    print("=" * 70)
    print("实验 1  自由度选型：4/5/6 自由度各能干什么")
    print("-" * 70)
    # 平面 2 连杆可达半径（大臂+小臂）
    L1, L2 = 0.15, 0.12                  # 大臂 15cm，小臂 12cm
    reach_max = L1 + L2
    reach_min = abs(L1 - L2)
    print(f"两连杆机械臂：大臂 {L1*100:.0f}cm + 小臂 {L2*100:.0f}cm")
    print(f"可达半径 {reach_min*100:.0f}~{reach_max*100:.0f}cm（平面内任意位置）")
    rows = [
        (4, "平面位置(XY)+底座旋转", "抓取摆放，姿态不可控"),
        (5, "空间位置(XYZ)+1个姿态", "大多数抓取够用"),
        (6, "空间位置+完整姿态(3轴)", "任意姿态，最灵活"),
    ]
    print(f"{'自由度':<8}{'能力':<22}{'适用'}")
    for dof, ability, use in rows:
        print(f"{dof:<8}{ability:<22}{use}")
    print("要点：4 轴够摆放、5 轴够抓取、6 轴才姿态自由；自由度越多越贵越难控。")
    return reach_min, reach_max, rows


def torque_at(angle_deg, L=0.27, m_load=0.2, m_arm=0.3):
    """肩关节扭矩 = 负载重力×水平距离 + 臂自重×重心距离。"""
    a = np.deg2rad(angle_deg)            # 与竖直方向夹角
    d_load = L * np.sin(a)               # 负载水平距离
    d_arm = (L / 2) * np.sin(a)          # 臂重心水平距离
    tau = m_load * G * d_load + m_arm * G * d_arm
    return tau


def exp2():
    print("=" * 70)
    print("实验 2  关节扭矩：同一负载，姿态不同扭矩差很多")
    print("-" * 70)
    print("负载 200g，臂自重 300g，臂长 27cm")
    angles = [0, 30, 60, 90]
    vals = []
    for a in angles:
        tau = torque_at(a)
        vals.append(tau)
        print(f"臂与竖直夹角 {a:>2}° → 肩关节扭矩 {tau:.3f} N·m")
    print(f"竖直时扭矩≈0（重力沿臂方向），水平伸出达 {vals[-1]:.3f} N·m")
    print(f"从 30° 到 90°，扭矩从 {vals[1]:.3f} 增到 {vals[-1]:.3f} N·m，翻倍")
    print("要点：越接近水平，力臂越长、扭矩越大——舵机要按最坏姿态选。")
    return angles, vals


def exp3():
    print("=" * 70)
    print("实验 3  防倾覆：伸出后重心别超出底座")
    print("-" * 70)
    # 底座半径（支撑面），底盘重量 vs 臂+负载
    base_r = 0.10                        # 底座支撑半径 10cm
    m_base = 1.5                         # 底盘 1.5kg
    m_arm_total = 0.5                    # 臂+负载 0.5kg
    # 臂全伸时，其重心水平距离 = 0.15m
    d_arm = 0.15
    x_cog = (m_arm_total * d_arm) / (m_base + m_arm_total)
    print(f"底盘 {m_base}kg（支撑半径 {base_r*100:.0f}cm）+ 臂负载 {m_arm_total}kg")
    print(f"臂全伸时整体重心偏移 {x_cog*100:.1f}cm")
    print(f"支撑半径 {base_r*100:.0f}cm → {'安全' if x_cog < base_r else '会翻！'}")
    # 求解不翻的最大臂负载距离
    d_max = base_r * (m_base + m_arm_total) / m_arm_total
    print(f"不翻的最大伸出距离 {d_max*100:.1f}cm（超过就倾覆）")
    print("要点：加宽底座或加重底盘能防止伸臂翻车。")
    return base_r, x_cog, d_max


def exp4():
    print("=" * 70)
    print("实验 4  舵机选型：扭矩余量与安全系数")
    print("-" * 70)
    tau_max = torque_at(90)               # 最坏姿态扭矩
    safety = 2.0                          # 安全系数 2 倍
    need = tau_max * safety
    # 常见舵机扭矩（N·m）
    servos = [("SG90", 0.18), ("MG995", 0.98), ("MG996R", 1.27), ("大扭矩数字舵机", 2.5)]
    print(f"最坏姿态扭矩 {tau_max:.3f} N·m × 安全系数 {safety} = 需 ≥{need:.3f} N·m")
    print(f"{'舵机':<16}{'扭矩(N·m)':<12}{'够用?'}")
    for name, t in servos:
        print(f"{name:<16}{t:<12}{'是' if t >= need else '否'}")
    print("要点：按最坏姿态算扭矩再乘 2 倍余量，别让舵机长期满负荷。")
    return tau_max, need, servos


def plot_exp1(reach_min, reach_max, rows):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    dofs = [r[0] for r in rows]
    # 用"可控姿态维度"做示意高度
    ability = [1, 2, 3]
    ax.bar([str(d) for d in dofs], ability, color=[BLUE, ORANGE, GREEN], width=0.55)
    for i, a in enumerate(ability):
        ax.text(i, a + 0.08, ["位置", "位置+姿态", "完整姿态"][i],
                ha="center", fontproperties=_FONT, fontsize=9)
    ax.set_xlabel("自由度数量", fontproperties=_FONT)
    ax.set_ylabel("姿态控制维度", fontproperties=_FONT)
    ax.set_title(f"自由度越多姿态越自由（工作半径 {reach_min*100:.0f}~{reach_max*100:.0f}cm）",
                 fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig13-01-dof-workspace.png", dpi=150)
    print("已生成 fig13-01-dof-workspace.png")


def plot_exp2(angles, vals):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.plot(angles, vals, "o-", lw=2, color=RED, markersize=8)
    for a, v in zip(angles, vals):
        ax.annotate(f"{v:.2f}", (a, v), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontproperties=_FONT, fontsize=9)
    ax.set_xlabel("臂与竖直方向夹角 (°)", fontproperties=_FONT)
    ax.set_ylabel("肩关节扭矩 (N·m)", fontproperties=_FONT)
    ax.set_title("越接近水平，扭矩越大", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig13-02-joint-torque.png", dpi=150)
    print("已生成 fig13-02-joint-torque.png")


def plot_exp3(base_r, x_cog, d_max):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    # 底座支撑面
    ax.add_patch(plt.Rectangle((-base_r, -0.05), 2*base_r, 0.05, color=BLUE, alpha=0.6))
    ax.plot([-base_r, base_r], [0, 0], color=BLUE, lw=2)
    # 整体重心
    ax.scatter([x_cog], [0.02], c=GREEN if x_cog < base_r else RED, s=120, zorder=5)
    ax.annotate(f"整体重心\n{x_cog*100:.1f}cm",
                (x_cog, 0.02), textcoords="offset points", xytext=(0, 20),
                ha="center", fontproperties=_FONT, fontsize=9)
    # 支撑边界
    ax.axvline(base_r, ls="--", color=RED, label="支撑边界")
    ax.axvline(-base_r, ls="--", color=RED)
    ax.set_xlim(-0.15, 0.2); ax.set_ylim(-0.06, 0.12)
    ax.set_aspect("equal")
    ax.set_title(f"防倾覆：重心 {x_cog*100:.1f}cm vs 支撑半径 {base_r*100:.0f}cm",
                 fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig13-03-tip-over.png", dpi=150)
    print("已生成 fig13-03-tip-over.png")


if __name__ == "__main__":
    rmin, rmax, rows = exp1()
    angles, vals = exp2()
    br, xcog, dmax = exp3()
    exp4()
    if "--plot" in sys.argv:
        print("-" * 70)
        plot_exp1(rmin, rmax, rows)
        plot_exp2(angles, vals)
        plot_exp3(br, xcog, dmax)
