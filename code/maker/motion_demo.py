#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 05 篇《运动控制：前进转弯画圆》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  差速底盘走圆弧：左右轮速比 → 转弯半径（用第 04 篇公式）
  实验 2  走一个完整圆：周长、时间、左右轮各走多远
  实验 3  串口指令解析：把 "F200" 这类指令翻译成 v/ω
  实验 4  原地转向 vs 大半径转弯：角速度与线速度的取舍

只用 numpy / matplotlib。运行：
    python3 motion_demo.py          # 打印全部数字
    python3 motion_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import math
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

BLUE, RED, GREEN, ORANGE, PURPLE = "#2563eb", "#dc2626", "#059669", "#ea580c", "#7c3aed"
FIGDIR = "/workspace/robotics-blog/maker-tutorial/05-motion-control/figs"
L = 0.16  # 轮距 m


def diff_kin(vl, vr):
    v = (vl + vr) / 2
    omega = (vr - vl) / L
    R = v / omega if abs(omega) > 1e-9 else float("inf")
    return v, omega, R


# ============================================================
# 实验 1：左右轮速比 → 转弯半径
# ============================================================
def exp_ratio():
    print("=" * 70)
    print("实验 1  差速底盘走圆弧：固定 vr=0.4m/s，改变左右轮速比")
    print("=" * 70)
    print(f"{'vl(m/s)':>9}{'速比vl/vr':>11}{'曲率半径R':>12}{'状态'}")
    print("-" * 70)
    vr = 0.4
    rows = []
    for vl in [0.4, 0.32, 0.24, 0.16, 0.08, 0.0, -0.4]:
        v, omega, R = diff_kin(vl, vr)
        ratio = vl / vr
        state = "直行" if abs(omega) < 1e-9 else ("原地自转" if abs(v) < 1e-9 else "圆弧")
        rs = "∞" if math.isinf(R) else f"{abs(R):.3f}m"
        print(f"{vl:>9.2f}{ratio:>11.2f}{rs:>12}  {state}")
        rows.append((ratio, abs(R) if not math.isinf(R) else 100))
    print("-" * 70)
    print("公式：R = L·(vl+vr) / [2(vr-vl)]。速比越接近 1，半径越大；"
          "速比为 -1（等速反向）时原地自转。")
    return rows


# ============================================================
# 实验 2：走一个完整圆
# ============================================================
def exp_circle():
    print("=" * 70)
    print("实验 2  让小车走一个完整圆（vl=0.24, vr=0.4m/s）")
    print("=" * 70)
    vl, vr = 0.24, 0.4
    v, omega, R = diff_kin(vl, vr)
    circumference = 2 * math.pi * abs(R)
    T = circumference / v
    dist_l = vl * T
    dist_r = vr * T
    print(f"车体线速度 v = {v:.3f} m/s")
    print(f"角速度 ω = {omega:.3f} rad/s ({math.degrees(omega):.1f} °/s)")
    print(f"转弯半径 R = {abs(R):.3f} m")
    print(f"圆周长 = {circumference:.3f} m")
    print(f"走一圈用时 T = 周长/v = {T:.3f} s")
    print(f"外轮(右)走 {dist_r:.3f} m，内轮(左)走 {dist_l:.3f} m")
    print(f"两轮路程差 = {dist_r - dist_l:.3f} m = 2π·L = {2*math.pi*L:.3f} m（每圈固定）")
    print("-" * 70)
    print("要点：每走一圈，外轮比内轮多走恰好 2π·L（一个轮距的周长），与转弯半径无关；"
          "这是差速底盘里程计和画圆的基础。")
    return {"v": v, "omega": omega, "R": abs(R), "T": T,
            "dist_l": dist_l, "dist_r": dist_r}


# ============================================================
# 实验 3：串口指令解析
# ============================================================
def parse_cmd(cmd):
    """把 'F200'（前进200）翻译成 (v, omega)。简化映射。"""
    cmd = cmd.strip().upper()
    if not cmd:
        return 0.0, 0.0
    op, val = cmd[0], float(cmd[1:])
    v_max = 0.4
    if op == "F":      # 前进
        return v_max * val / 255, 0.0
    if op == "B":      # 后退
        return -v_max * val / 255, 0.0
    if op == "L":      # 左转（原地）
        return 0.0, val / 255 * 2.5
    if op == "R":      # 右转（原地）
        return 0.0, -val / 255 * 2.5
    if op == "S":      # 停止
        return 0.0, 0.0
    return 0.0, 0.0


def exp_serial():
    print("=" * 70)
    print("实验 3  串口指令解析（协议：F/B=前进后退, L/R=原地转向, S=停止）")
    print("=" * 70)
    print(f"{'指令':>8}{'含义':<12}{'v(m/s)':>9}{'ω(rad/s)':>10}")
    print("-" * 70)
    cmds = [("F255", "全速前进"), ("F128", "半速前进"), ("B200", "后退"),
            ("L200", "左转"), ("R100", "右转慢"), ("S0", "停止")]
    rows = []
    for cmd, meaning in cmds:
        v, omega = parse_cmd(cmd)
        print(f"{cmd:>8}{meaning:<12}{v:>9.3f}{omega:>10.3f}")
        rows.append((cmd, v, omega))
    print("-" * 70)
    print("注意：F/B 给线速度、L/R 给角速度、两者可叠加（如 F200L100 边走边转），"
          "完整协议在付费版。这里先建立'指令→v/ω→轮速'的映射思路。")
    return rows


# ============================================================
# 实验 4：原地转向 vs 大半径转弯
# ============================================================
def exp_turn_types():
    print("=" * 70)
    print("实验 4  原地转向 vs 大半径转弯")
    print("=" * 70)
    print(f"{'方式':<14}{'vl':>7}{'vr':>7}{'v':>7}{'ω':>8}{'R':>9}")
    print("-" * 70)
    cases = [("原地左转", -0.2, 0.2), ("急左转", 0.0, 0.4),
             ("缓左转", 0.3, 0.4), ("直行", 0.4, 0.4)]
    rows = []
    for name, vl, vr in cases:
        v, omega, R = diff_kin(vl, vr)
        rs = "∞" if math.isinf(R) else f"{abs(R):.2f}m"
        print(f"{name:<14}{vl:>7.2f}{vr:>7.2f}{v:>7.3f}{omega:>8.3f}{rs:>9}")
        rows.append((name, vl, vr, v, omega, R))
    print("-" * 70)
    print("取舍：原地转向最灵活但费时、轮胎磨损大；缓转弯快但要空间。"
          "路径规划时按障碍物距离选——这正是第 07 篇避障状态机要用的。")
    return rows


# ============================================================
# 绘图
# ============================================================
def plot_all(ratio_rows, circle, serial_rows, turn_rows):
    import os
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：速比与转弯半径 + 圆形轨迹 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    ratios = [r[0] for r in ratio_rows]
    radii = [r[1] for r in ratio_rows]
    ax1.plot(ratios, radii, "o-", lw=2.5, color=BLUE)
    ax1.axvline(1.0, color=PURPLE, ls="--", lw=1.5)
    ax1.text(1.0, max(radii) * 0.5, "速比=1 直行", fontproperties=_FONT,
             color=PURPLE, fontsize=9, ha="right")
    ax1.set_xlabel("左右轮速比 vl/vr", fontproperties=_FONT)
    ax1.set_ylabel("转弯半径 R (m)", fontproperties=_FONT)
    ax1.set_title("速比越接近 1，转弯半径越大", fontproperties=_FONT)

    # 圆形轨迹
    R = circle["R"]
    theta = np.linspace(0, 2 * np.pi, 200)
    cx, cy = R, 0
    x = cx - R * np.cos(theta)
    y = R * np.sin(theta)
    ax2.plot(x, y, lw=2.5, color=GREEN)
    ax2.plot(0, 0, "o", color=RED, ms=9, label="小车起点")
    ax2.plot(cx, cy, "x", color=PURPLE, ms=10, mew=2, label="圆心")
    ax2.plot([cx, cx], [0, R], ls="--", color=PURPLE, lw=1.5)
    ax2.text(cx / 2, R / 2 + 0.01, f"R={R:.2f}m", fontproperties=_FONT,
             color=PURPLE, fontsize=10)
    ax2.set_aspect("equal")
    ax2.set_xlabel("x (m)", fontproperties=_FONT)
    ax2.set_ylabel("y (m)", fontproperties=_FONT)
    ax2.set_title(f"画一个圆：用时 {circle['T']:.1f}s", fontproperties=_FONT)
    ax2.legend(prop=_FONT, fontsize=9)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig05-01-radius-and-circle.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：串口指令 → v/ω 条形 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    labels = [r[0] for r in serial_rows]
    vs = [r[1] for r in serial_rows]
    omegas = [r[2] for r in serial_rows]
    ax1.bar(labels, vs, color=[GREEN if v > 0 else (RED if v < 0 else "#9ca3af") for v in vs])
    ax1.set_ylabel("线速度 v (m/s)", fontproperties=_FONT)
    ax1.set_title("串口指令 → 线速度", fontproperties=_FONT)
    ax1.axhline(0, color="#111827", lw=0.8)
    ax2.bar(labels, omegas, color=[BLUE if w > 0 else (ORANGE if w < 0 else "#9ca3af") for w in omegas])
    ax2.set_ylabel("角速度 ω (rad/s)", fontproperties=_FONT)
    ax2.set_title("串口指令 → 角速度", fontproperties=_FONT)
    ax2.axhline(0, color="#111827", lw=0.8)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig05-02-serial-command.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：四种转向方式对比 ----
    fig, ax = plt.subplots(figsize=(9, 4.6))
    names = [r[0] for r in turn_rows]
    omegas = [abs(r[4]) for r in turn_rows]
    vlin = [r[3] for r in turn_rows]
    x = np.arange(len(names))
    ax.bar(x - 0.18, vlin, 0.36, color=BLUE, label="线速度 v")
    ax.bar(x + 0.18, omegas, 0.36, color=ORANGE, label="角速度 ω")
    ax.set_xticks(x)
    ax.set_xticklabels(names, fontproperties=_FONT)
    ax.set_ylabel("数值", fontproperties=_FONT)
    ax.set_title("四种转向：线速度与角速度的取舍", fontproperties=_FONT)
    ax.legend(prop=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig05-03-turn-comparison.png", dpi=150)
    plt.close(fig)
    print("已生成 figs/fig05-01/02/03 三张图")


def main():
    ratio_rows = exp_ratio()
    print()
    circle = exp_circle()
    print()
    serial_rows = exp_serial()
    print()
    turn_rows = exp_turn_types()
    if "--plot" in sys.argv:
        print()
        plot_all(ratio_rows, circle, serial_rows, turn_rows)


if __name__ == "__main__":
    main()
