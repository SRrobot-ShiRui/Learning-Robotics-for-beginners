#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 15 篇《爪子工程：夹爪设计与抓得稳》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  夹持力：舵机扭矩 → 指尖夹持力，随开口大小怎么变
  实验 2  三爪包络：三爪 120° 均布能包住什么尺寸的物体
  实验 3  抓取稳定角：物体重心偏高时，多大倾角会滑落
  实验 4  指尖摩擦：不同材质的摩擦系数决定最小夹持力

只用 numpy / matplotlib。运行：
    python3 gripper_demo.py          # 打印全部数字
    python3 gripper_demo.py --plot   # 额外生成 figs/ 下三张图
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

plt.rcParams["font.family"] = _FONT.get_name()
plt.rcParams["axes.unicode_minus"] = False

FIGDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figs")


# ============ 实验 1：舵机扭矩 → 指尖夹持力 ============
def grip_force(torque_nm, finger_len_m, open_ratio):
    """舵机扭矩经连杆传到指尖的夹持力（简化：力 = 扭矩/力臂，开口越大连杆角越差）。

    open_ratio 0~1，开口越大机械利益越低，指尖力越小。
    """
    base = torque_nm / finger_len_m                     # 理论最大指尖力
    efficiency = 1.0 - 0.55 * open_ratio                # 开口损失，0→1: 1.0→0.45
    return base * efficiency


def exp1():
    print("=" * 70)
    print("实验 1  舵机扭矩 → 指尖夹持力（舵机 0.6 N·m，指尖力臂 5cm）")
    print("-" * 70)
    torque, arm = 0.6, 0.05
    print(f"理论最大指尖力 = {torque}/{arm} = {torque/arm:.0f}N（开口最小）")
    rows = []
    for ratio in [0.0, 0.25, 0.5, 0.75, 1.0]:
        f = grip_force(torque, arm, ratio)
        rows.append((ratio, f))
        print(f"开口 {ratio*100:>3.0f}%：指尖夹持力 {f:5.1f}N")
    print("要点：同一舵机，开口越大指尖力越小——夹大物体时“力”会打折，"
          "选舵机要按最不利开口算。")
    return rows


# ============ 实验 2：三爪包络 ============
def exp2():
    print("=" * 70)
    print("实验 2  三爪 120° 均布能包住多大的物体")
    print("-" * 70)
    # 三爪指尖到中心距离 r，内切圆半径决定能夹的最大圆柱直径
    # 相邻两爪 120°，包络正三角形，内切圆半径 = r/2
    radii = [0.03, 0.05, 0.08, 0.10]   # 指尖到中心 3~10cm
    rows = []
    for r in radii:
        inscribed = r / 2              # 内切圆半径
        max_d = 2 * inscribed          # 最大圆柱直径
        rows.append((r, max_d))
        print(f"指尖半径 {r*100:4.0f}cm → 可夹最大圆柱直径 {max_d*100:4.0f}cm")
    print("要点：三爪 120° 均布围成正三角形，内切圆半径是指尖张开半径的一半，"
          "所以能夹的最大圆柱直径约等于指尖半径——想夹 8cm 的球，指尖张开半径至少 8cm。")
    return rows


# ============ 实验 3：抓取稳定角 ============
def slide_angle(mu):
    """物体开始滑落的倾角：tanθ = μ，θ = arctan(μ)。"""
    return np.degrees(np.arctan(mu))


def exp3():
    print("=" * 70)
    print("实验 3  抓取稳定角：物体多斜会滑落")
    print("-" * 70)
    mats = [("光滑塑料", 0.2), ("橡胶垫", 0.8), ("硅胶垫", 1.2), ("砂纸", 1.5)]
    rows = []
    for name, mu in mats:
        ang = slide_angle(mu)
        rows.append((name, mu, ang))
        print(f"{name:<8} 摩擦系数 μ={mu:.1f} → 滑落临界倾角 {ang:5.1f}°")
    print("要点：加一层硅胶垫，摩擦系数从 0.2 升到 1.2，抗滑倾角从 11° 提到 50°——"
          "指尖贴防滑垫比加舵机扭矩便宜得多。")
    return rows


# ============ 实验 4：最小夹持力 ============
def exp4():
    print("=" * 70)
    print("实验 4  夹 200g 物体要多大夹持力")
    print("-" * 70)
    mass, g = 0.2, 9.8
    weight = mass * g
    print(f"物体重力 = {mass}×{g} = {weight:.2f}N")
    for name, mu in [("光滑塑料", 0.2), ("硅胶垫", 1.2)]:
        # 两指夹持，每指法向力 N，摩擦力 2·μ·N ≥ 重力 → N ≥ 重力/(2μ)
        n_min = weight / (2 * mu)
        print(f"{name:<8} μ={mu:.1f} → 每指最小法向力 {n_min:.2f}N "
              f"（总夹持力 {2*n_min:.2f}N）")
    print("要点：摩擦系数翻 6 倍，需要的夹持力降到 1/6——防滑垫是性价比最高的升级。")
    return


# ============ 绘图 ============
def plot_all(rows1, rows2, rows3):
    os.makedirs(FIGDIR, exist_ok=True)

    # 图 1：开口-夹持力
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ratios = [r[0] for r in rows1]
    forces = [r[1] for r in rows1]
    ax.plot([x * 100 for x in ratios], forces, "o-", color="#F18F01", lw=2.5, ms=8)
    for x, y in zip(ratios, forces):
        ax.text(x * 100, y + 1.5, f"{y:.1f}N", ha="center",
                fontproperties=_FONT, fontsize=9)
    ax.set_xlabel("开口比例 (%)", fontproperties=_FONT)
    ax.set_ylabel("指尖夹持力 (N)", fontproperties=_FONT)
    ax.set_title("开口越大，指尖力越小", fontproperties=_FONT)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig15-01-grip-force.png", dpi=150)
    plt.close(fig)

    # 图 2：三爪包络示意图
    fig, ax = plt.subplots(figsize=(6.5, 6.5))
    r = 0.08
    ang = np.deg2rad([90, 210, 330])
    finger_xy = [(r * np.cos(a), r * np.sin(a)) for a in ang]
    # 三爪连线（包络正三角形）
    tri = np.array(finger_xy + [finger_xy[0]])
    ax.plot(tri[:, 0], tri[:, 1], "--", color="#2E86AB", lw=2, label="三爪包络")
    # 内切圆（最大可夹圆柱）
    inscribed = r / 2
    circ = plt.Circle((0, 0), inscribed, color="#F18F01", alpha=0.3,
                      label=f"可夹圆柱 Ø{inscribed*200:.0f}cm")
    ax.add_patch(circ)
    for i, (x, y) in enumerate(finger_xy):
        ax.plot(x, y, "o", color="#A23B72", ms=14)
        ax.plot([0, x], [0, y], color="gray", lw=1, alpha=0.5)
        ax.text(x * 1.25, y * 1.25, f"爪{i+1}", fontproperties=_FONT,
                ha="center", fontsize=10)
    ax.plot(0, 0, "k+", ms=12)
    ax.text(0.005, -0.01, "中心", fontproperties=_FONT, fontsize=9)
    ax.set_title(f"三爪 120° 均布：指尖半径 {r*100:.0f}cm", fontproperties=_FONT)
    ax.legend(prop=_FONT, fontsize=9, loc="upper right")
    ax.set_xlim(-0.13, 0.13)
    ax.set_ylim(-0.13, 0.13)
    ax.set_aspect("equal")
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig15-02-three-finger-envelope.png", dpi=150)
    plt.close(fig)

    # 图 3：摩擦系数-滑落角
    fig, ax = plt.subplots(figsize=(7, 4.5))
    mus = np.linspace(0, 1.6, 100)
    angles = [slide_angle(m) for m in mus]
    ax.plot(mus, angles, color="#3B8C3B", lw=2.5)
    for name, mu, ang in rows3:
        ax.plot(mu, ang, "o", color="#A23B72", ms=8)
        ax.text(mu, ang + 1.5, f"{name}\n{ang:.0f}°", ha="center",
                fontproperties=_FONT, fontsize=8)
    ax.set_xlabel("摩擦系数 μ", fontproperties=_FONT)
    ax.set_ylabel("滑落临界倾角 (°)", fontproperties=_FONT)
    ax.set_title("摩擦越大，越不容易滑落", fontproperties=_FONT)
    ax.set_ylim(0, 60)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig15-03-friction-angle.png", dpi=150)
    plt.close(fig)

    print("已生成 3 张配图于:", os.path.abspath(FIGDIR))


def main():
    rows1 = exp1()
    rows2 = exp2()
    rows3 = exp3()
    exp4()
    if "--plot" in sys.argv:
        plot_all(rows1, rows2, rows3)


if __name__ == "__main__":
    main()
