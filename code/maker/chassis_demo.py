#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 04 篇《机械结构：从图纸到能跑的底盘》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  差速底盘运动学：左右轮速 → 线速度/角速度/转弯半径
  实验 2  转弯半径怎么由轮距与左右轮速差决定
  实验 3  轮径与越障/速度的关系
  实验 4  阿克曼 vs 差速 vs 麦克纳姆 三种底盘对比

只用 numpy / matplotlib。运行：
    python3 chassis_demo.py          # 打印全部数字
    python3 chassis_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Rectangle, FancyArrowPatch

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

BLUE, RED, GREEN, ORANGE, PURPLE = "#2563eb", "#dc2626", "#059669", "#ea580c", "#7c3aed"
FIGDIR = "/workspace/robotics-blog/maker-tutorial/04-chassis-mechanics/figs"

WHEEL_BASE = 0.16  # 轮距 L = 0.16 m（左右轮中心距，默认）


# ============================================================
# 实验 1：差速运动学
# ============================================================
def differential(vl, vr, L=WHEEL_BASE):
    """左右轮线速度 vl/vr (m/s) → (v 线速度, omega 角速度, R 转弯半径)。"""
    v = (vl + vr) / 2
    omega = (vr - vl) / L
    if abs(omega) < 1e-9:
        R = float("inf")
    else:
        R = v / omega
    return v, omega, R


def exp_kinematics():
    print("=" * 70)
    print(f"实验 1  差速底盘运动学（轮距 L={WHEEL_BASE*100:.0f}cm）")
    print("=" * 70)
    print(f"{'左轮m/s':>8}{'右轮m/s':>8}{'线速度v':>10}{'角速度ω':>10}{'转弯半径R':>12}  状态")
    print("-" * 70)
    cases = [(0.2, 0.2), (0.0, 0.2), (0.1, 0.3), (0.2, 0.0), (0.3, 0.1), (-0.2, 0.2)]
    rows = []
    for vl, vr in cases:
        v, omega, R = differential(vl, vr)
        if abs(omega) < 1e-9:
            state = "直行"
            rs = "∞"
        elif abs(vl + vr) < 1e-9:
            state = "原地转向"
            rs = "0"
        else:
            state = "转弯"
            rs = f"{abs(R):.3f}m"
        print(f"{vl:>8.2f}{vr:>8.2f}{v:>10.3f}{omega:>10.3f}{rs:>12}  {state}")
        rows.append((vl, vr, v, omega, R))
    print("-" * 70)
    print("公式：v=(vl+vr)/2，ω=(vr-vl)/L，R=v/ω。两轮同速直行；一停一转绕停轮转；"
          "等速反向原地自转。")
    return rows


# ============================================================
# 实验 2：转弯半径与轮距、轮速差
# ============================================================
def exp_radius():
    print("=" * 70)
    print("实验 2  转弯半径 R = L·(vl+vr) / [2(vr-vl)]")
    print("=" * 70)
    print("固定 vr=0.3m/s，改变左轮速；轮距 L=0.16m")
    print(f"{'左轮vl':>8}{'速度差':>10}{'转弯半径R':>12}")
    print("-" * 70)
    vr = 0.3
    rows = []
    for vl in [0.0, 0.1, 0.15, 0.2, 0.25, 0.28]:
        v, omega, R = differential(vl, vr)
        print(f"{vl:>8.2f}{vr-vl:>10.2f}{abs(R):>12.3f}m")
        rows.append((vl, abs(R)))
    print("-" * 70)
    print("读法：左轮越慢（速度差越大），转弯半径越小，转得越急；"
          "vl=vr 时速度差为 0，R→∞ 即直行。")
    # 轮距影响
    print("固定 vl=0.1, vr=0.3，改变轮距：")
    for L in [0.10, 0.16, 0.24, 0.30]:
        v, omega, R = differential(0.1, 0.3, L=L)
        print(f"  L={L*100:.0f}cm → R={abs(R):.3f}m")
    return rows


# ============================================================
# 实验 3：轮径与速度/越障
# ============================================================
def exp_wheel():
    print("=" * 70)
    print("实验 3  轮径 D、转速 n 与线速度 v = π·D·n")
    print("=" * 70)
    print("减速电机输出轴约 120rpm，看不同轮径的车速：")
    print(f"{'轮径mm':>8}{'周长cm':>10}{'车速m/s':>10}{'km/h':>9}")
    print("-" * 70)
    n_rps = 120 / 60  # 120rpm = 2 转/秒
    rows = []
    for D_mm in [50, 65, 80, 100, 120]:
        D = D_mm / 1000
        circ = np.pi * D
        v = circ * n_rps
        print(f"{D_mm:>8}{circ*100:>10.1f}{v:>10.3f}{v*3.6:>9.2f}")
        rows.append((D_mm, v))
    print("-" * 70)
    # 越障能力：轮径越大越容易越过台阶
    print("越障经验：轮半径约为最大可越台阶高度的 2 倍以上更稳。")
    for D_mm in [50, 80, 120]:
        step = D_mm / 2 / 2
        print(f"  轮径 {D_mm}mm → 建议台阶 ≤ {step:.0f}mm")
    return rows


# ============================================================
# 实验 4：三种底盘对比
# ============================================================
def exp_chassis_types():
    print("=" * 70)
    print("实验 4  三种底盘构型对比")
    print("=" * 70)
    data = [
        ("差速两轮+万向轮", "简单/便宜", "好", "靠轮速差", "入门小车主力"),
        ("阿克曼转向", "中等/需舵机", "一般(有最小转弯半径)", "前轮转向", "像汽车,高速稳"),
        ("麦克纳姆轮", "贵/复杂", "差一些", "全向平移", "需要原地横移的场合"),
    ]
    print(f"{'构型':<16}{'成本/复杂度':<14}{'越障':<18}{'转向方式':<12}{'适用'}")
    print("-" * 70)
    for name, cost, obst, steer, use in data:
        print(f"{name:<16}{cost:<14}{obst:<18}{steer:<12}{use}")
    print("-" * 70)
    print("结论：入门选差速——两电机+一万向轮，控制最简单，运动学最直观；"
          "要像汽车跑得快选阿克曼；要横移选麦克纳姆。")
    return data


# ============================================================
# 绘图
# ============================================================
def plot_all(kin_rows, radius_rows, wheel_rows, types):
    import os
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：差速底盘示意 + 三种运动状态 ----
    fig, axes = plt.subplots(1, 3, figsize=(13, 4))
    titles = ["直行：两轮同速", "转弯：内慢外快", "原地自转：等速反向"]
    vls = [0.2, 0.1, -0.2]
    vrs = [0.2, 0.3, 0.2]
    for ax, title, vl, vr in zip(axes, titles, vls, vrs):
        ax.set_xlim(-1.2, 1.2)
        ax.set_ylim(-1.2, 1.2)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title(title, fontproperties=_FONT, fontsize=11)
        # 车体
        ax.add_patch(Rectangle((-0.5, -0.35), 1.0, 0.7, fc="#dbeafe", ec=BLUE, lw=2))
        # 左右轮
        ax.add_patch(Rectangle((-0.6, -0.25), 0.12, 0.5, fc="#374151"))
        ax.add_patch(Rectangle((0.48, -0.25), 0.12, 0.5, fc="#374151"))
        # 前万向轮
        ax.add_patch(Circle((0, 0.5), 0.1, fc=GREEN, ec="none"))
        # 速度箭头：长度按速度大小缩放但设下限，方向由正负决定
        import math
        for x0, speed in [(-0.62, vl), (0.62, vr)]:
            length = 0.25 + 0.9 * abs(speed)   # 固定基线 + 速度缩放
            c = ORANGE if speed >= 0 else RED
            ax.add_patch(FancyArrowPatch((x0, 0), (x0 + math.copysign(length, speed), 0),
                                         arrowstyle="-|>", mutation_scale=14,
                                         color=c, lw=2.5))
        ax.text(0, -0.62, f"vl={vl}  vr={vr} m/s", fontproperties=_FONT,
                ha="center", fontsize=9)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig04-01-differential-motion.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：转弯半径曲线 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    vls = [r[0] for r in radius_rows]
    Rs = [r[1] for r in radius_rows]
    ax1.plot(vls, Rs, "o-", lw=2.5, color=BLUE)
    ax1.set_xlabel("左轮速度 vl (m/s)", fontproperties=_FONT)
    ax1.set_ylabel("转弯半径 R (m)", fontproperties=_FONT)
    ax1.set_title("左轮越慢，转弯越急", fontproperties=_FONT)
    ax1.text(0.15, max(Rs) * 0.5, "vl→vr 时 R→∞（直行）",
             fontproperties=_FONT, fontsize=9, color=PURPLE)

    Ds = [r[0] for r in wheel_rows]
    vs = [r[1] for r in wheel_rows]
    ax2.plot(Ds, vs, "s-", lw=2.5, color=GREEN)
    ax2.set_xlabel("轮径 (mm)", fontproperties=_FONT)
    ax2.set_ylabel("车速 (m/s)", fontproperties=_FONT)
    ax2.set_title("轮径越大，同转速车速越快", fontproperties=_FONT)
    for d, v in zip(Ds, vs):
        ax2.text(d, v + 0.005, f"{v:.2f}", ha="center", fontproperties=_FONT, fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig04-02-turn-radius-and-wheel.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：三种底盘对比雷达式柱状 ----
    fig, ax = plt.subplots(figsize=(9, 4.6))
    names = ["差速两轮", "阿克曼", "麦克纳姆"]
    # 评分（1-5，示意）：成本优势/转向灵活/越障/控制简单/全向能力
    scores = {
        "成本优势": [5, 3, 2],
        "转向灵活": [5, 3, 5],
        "越障能力": [4, 3, 2],
        "控制简单": [5, 3, 2],
        "全向能力": [1, 1, 5],
    }
    x = np.arange(len(names))
    w = 0.15
    colors = [BLUE, GREEN, ORANGE, PURPLE, RED]
    for i, (metric, vals) in enumerate(scores.items()):
        ax.bar(x + (i - 2) * w, vals, w, label=metric, color=colors[i])
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontproperties=_FONT)
    ax.set_ylabel("评分 (1-5)", fontproperties=_FONT)
    ax.set_title("三种底盘构型对比", fontproperties=_FONT)
    ax.legend(prop=_FONT, fontsize=8, ncol=3)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig04-03-chassis-comparison.png", dpi=150)
    plt.close(fig)
    print("已生成 figs/fig04-01/02/03 三张图")


def main():
    kin_rows = exp_kinematics()
    print()
    radius_rows = exp_radius()
    print()
    wheel_rows = exp_wheel()
    print()
    types = exp_chassis_types()
    if "--plot" in sys.argv:
        print()
        plot_all(kin_rows, radius_rows, wheel_rows, types)


if __name__ == "__main__":
    main()
