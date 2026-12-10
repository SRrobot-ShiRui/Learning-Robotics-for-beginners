#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 14 篇《舵机驱动与示教编程》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  PCA9685 分辨率：12 位在 50Hz 下每级多少 µs、舵机能分几度
  实验 2  正运动学：二连杆机械臂给定关节角，末端落在哪
  实验 3  示教回放：记录 3 个示教点，关节空间插值 vs 直角空间插值的轨迹差异
  实验 4  插值点数：示教点之间插几步才平滑

只用 numpy / matplotlib。运行：
    python3 servo_teach_demo.py          # 打印全部数字
    python3 servo_teach_demo.py --plot   # 额外生成 figs/ 下三张图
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


# ============ 实验 1：PCA9685 分辨率 ============
def exp1():
    print("=" * 70)
    print("实验 1  PCA9685 的 12 位分辨率到底有多细")
    print("-" * 70)
    pwm_hz = 50
    period_us = 1_000_000 / pwm_hz          # 20000 µs
    ticks = 4096                            # 12 位
    us_per_tick = period_us / ticks         # 每级 µs
    print(f"PWM 频率 {pwm_hz}Hz → 周期 {period_us:.0f}µs")
    print(f"12 位 = {ticks} 级 → 每级 {us_per_tick:.3f}µs")
    # 舵机有效脉宽 500~2500µs，对应 0~180°
    lo, hi = 500.0, 2500.0
    span_ticks = (hi - lo) / us_per_tick
    deg_per_tick = 180.0 / span_ticks
    print(f"舵机有效脉宽 {lo:.0f}~{hi:.0f}µs，占 {span_ticks:.0f} 级")
    print(f"角度分辨率 = 180° / {span_ticks:.0f} ≈ {deg_per_tick:.4f}°/级")
    print("要点：舵机本身齿轮间隙约 1°，PCA9685 的 0.44°/级细分比机械间隙还细，"
          "瓶颈在机械不在电子。")
    return dict(period_us=period_us, us_per_tick=us_per_tick,
                span_ticks=span_ticks, deg_per_tick=deg_per_tick)


# ============ 实验 2：二连杆正运动学 ============
def fk(th1_deg, th2_deg, l1=1.0, l2=0.8):
    """二连杆平面机械臂正运动学，返回末端 (x, y)。"""
    t1, t2 = np.deg2rad(th1_deg), np.deg2rad(th2_deg)
    x = l1 * np.cos(t1) + l2 * np.cos(t1 + t2)
    y = l1 * np.sin(t1) + l2 * np.sin(t1 + t2)
    return x, y


def exp2():
    print("=" * 70)
    print("实验 2  正运动学：给定两个关节角，末端落在哪")
    print("-" * 70)
    poses = [(0, 0), (90, 0), (45, 90), (-30, 120)]
    rows = []
    for t1, t2 in poses:
        x, y = fk(t1, t2)
        r = np.hypot(x, y)
        rows.append((t1, t2, x, y, r))
        print(f"θ1={t1:>4}° θ2={t2:>4}° → 末端 (x={x:6.3f}, y={y:6.3f})  "
              f"距原点 {r:.3f}")
    print("要点：正运动学就是两次 cos/sin 相加，关节角一变末端立刻算出来——"
          "示教时记录的就是这些角度组合。")
    return rows


# ============ 实验 3：示教插值 关节空间 vs 直角空间 ============
def lerp(a, b, s):
    return a + (b - a) * s


def exp3():
    print("=" * 70)
    print("实验 3  示教回放：3 个点之间怎么插值")
    print("-" * 70)
    # 三个示教点（关节角）
    teach = [(0.0, 0.0), (60.0, -60.0), (110.0, -20.0)]
    pts_xyz = [fk(*p) for p in teach]
    print("示教点（关节角 → 末端）:")
    for (t1, t2), (x, y) in zip(teach, pts_xyz):
        print(f"  ({t1:5.1f}°,{t2:5.1f}°) → ({x:.3f},{y:.3f})")

    # 第一段插值：A→B，取 11 步
    n = 11
    s = np.linspace(0, 1, n)
    # 关节空间插值：角度线性 → 再算末端
    joint_path = np.array([fk(lerp(teach[0][0], teach[1][0], si),
                              lerp(teach[0][1], teach[1][1], si)) for si in s])
    # 直角空间插值：末端直线 → 逆解（这里用采样最近点近似，直接给直线）
    straight = np.array([(lerp(pts_xyz[0][0], pts_xyz[1][0], si),
                          lerp(pts_xyz[0][1], pts_xyz[1][1], si)) for si in s])
    # 关节空间路径偏离直线的最大垂距
    p0, p1 = np.array(pts_xyz[0]), np.array(pts_xyz[1])
    d = p1 - p0
    dev = []
    for q in joint_path:
        t = np.dot(q - p0, d) / np.dot(d, d)
        t = np.clip(t, 0, 1)
        foot = p0 + t * d
        dev.append(np.linalg.norm(q - foot))
    dev = np.array(dev)
    print(f"关节空间插值路径最大偏离直线 {dev.max()*100:.2f}cm（弧线）")
    print(f"直角空间插值为直线，偏离 0.00cm")
    print("要点：关节空间插值简单但末端走弧线；直角空间要走直线得实时逆解，"
          "代价是算力。示教回放一般先用关节空间够用。")
    return teach, np.array(pts_xyz), joint_path, straight, dev


# ============ 实验 4：插值点数与平滑度 ============
def exp4():
    print("=" * 70)
    print("实验 4  示教点之间插几步才不抖")
    print("-" * 70)
    # 真实示教：相邻两个示教点只差 20°（示教员手把手带一小段）
    teach_a, teach_b = (0.0, 0.0), (20.0, -15.0)
    x0, y0 = fk(*teach_a)
    x1, y1 = fk(*teach_b)
    print(f"相邻示教点：({teach_a[0]:.0f}°,{teach_a[1]:.0f}°)→"
          f"({teach_b[0]:.0f}°,{teach_b[1]:.0f}°)，末端走 "
          f"{np.hypot(x1-x0, y1-y0)*100:.1f}cm")
    for n in [2, 5, 10, 20]:
        s = np.linspace(0, 1, n)
        path = np.array([fk(lerp(teach_a[0], teach_b[0], si),
                            lerp(teach_a[1], teach_b[1], si)) for si in s])
        steps = np.linalg.norm(np.diff(path, axis=0), axis=1)
        # 20Hz 回放：每步 50ms，换算瞬时速度 cm/s
        print(f"插 {n:>2} 步：单帧最大跳变 {steps.max()*100:5.2f}cm  "
              f"平均 {steps.mean()*100:5.2f}cm  "
              f"20Hz回放速度 {steps.mean()*100*20:5.0f}cm/s")
    print("要点：示教回放不会一次跨 90°，而是相邻点间小步插值。插 10 步时单帧"
          "约 4.7cm，20Hz 下约 93cm/s——再密就平滑但更慢，一般每段插 10～20 步。")
    return


# ============ 绘图 ============
def plot_all(r1, rows, teach, pts_xyz, joint_path, straight, dev):
    os.makedirs(FIGDIR, exist_ok=True)

    # 图 1：PCA9685 分辨率
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.2))
    ticks = np.arange(0, 4097)
    us = ticks * r1["us_per_tick"]
    ax1.plot(ticks[::64], us[::64], color="#2E86AB", lw=1.5)
    ax1.axhline(500, color="#A23B72", ls="--", lw=1, label="500µs(0°)")
    ax1.axhline(2500, color="#F18F01", ls="--", lw=1, label="2500µs(180°)")
    ax1.set_xlabel("12 位计数值", fontproperties=_FONT)
    ax1.set_ylabel("脉宽 (µs)", fontproperties=_FONT)
    ax1.set_title("脉宽随计数值线性变化", fontproperties=_FONT)
    ax1.legend(prop=_FONT, fontsize=8)
    cats = ["每级 µs", "有效级数", "角度分辨率"]
    vals = [r1["us_per_tick"], r1["span_ticks"] / 100, r1["deg_per_tick"] * 100]
    bars = ax2.bar(cats, vals, color=["#2E86AB", "#A23B72", "#F18F01"])
    for b, v, lab in zip(bars, vals,
                         [f"{r1['us_per_tick']:.3f}µs",
                          f"{r1['span_ticks']:.0f}级",
                          f"{r1['deg_per_tick']:.4f}°"]):
        ax2.text(b.get_x() + b.get_width() / 2, v, lab, ha="center",
                 va="bottom", fontproperties=_FONT, fontsize=9)
    ax2.set_title("12 位分辨率换算", fontproperties=_FONT)
    ax2.set_ylim(0, max(vals) * 1.2)
    for lab in ax2.get_xticklabels():
        lab.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig14-01-pca9685-resolution.png", dpi=150)
    plt.close(fig)

    # 图 2：正运动学四个姿态
    fig, ax = plt.subplots(figsize=(7, 6))
    colors = ["#2E86AB", "#A23B72", "#F18F01", "#3B8C3B"]
    for (t1, t2, x, y, r), c in zip(rows, colors):
        t1r, t2r = np.deg2rad(t1), np.deg2rad(t2)
        elbow = (np.cos(t1r), np.sin(t1r))
        ax.plot([0, elbow[0], x], [0, elbow[1], y], "o-", color=c, lw=2,
                label=f"θ1={t1:.0f}°,θ2={t2:.0f}°")
        ax.text(x, y, f"  ({x:.2f},{y:.2f})", fontproperties=_FONT, fontsize=8)
    ax.axhline(0, color="gray", lw=0.5)
    ax.axvline(0, color="gray", lw=0.5)
    ax.set_xlabel("x (m)", fontproperties=_FONT)
    ax.set_ylabel("y (m)", fontproperties=_FONT)
    ax.set_title("二连杆正运动学：关节角 → 末端位置", fontproperties=_FONT)
    ax.legend(prop=_FONT, fontsize=8, loc="lower right")
    ax.axis("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig14-02-forward-kinematics.png", dpi=150)
    plt.close(fig)

    # 图 3：示教插值路径对比
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.plot(pts_xyz[:, 0], pts_xyz[:, 1], "o", color="#A23B72", ms=10,
            label="示教点", zorder=3)
    ax.plot(straight[:, 0], straight[:, 1], "--", color="#3B8C3B", lw=2,
            label="直角空间插值(直线)")
    ax.plot(joint_path[:, 0], joint_path[:, 1], "-", color="#F18F01", lw=2,
            label="关节空间插值(弧线)")
    ax.set_xlabel("x (m)", fontproperties=_FONT)
    ax.set_ylabel("y (m)", fontproperties=_FONT)
    ax.set_title(f"示教回放：关节插值最大偏离 {dev.max()*100:.1f}cm",
                 fontproperties=_FONT)
    ax.legend(prop=_FONT, fontsize=8)
    ax.axis("equal")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig14-03-teach-interpolation.png", dpi=150)
    plt.close(fig)

    print("已生成 3 张配图于:", os.path.abspath(FIGDIR))


def main():
    r1 = exp1()
    rows = exp2()
    teach, pts_xyz, joint_path, straight, dev = exp3()
    exp4()
    if "--plot" in sys.argv:
        plot_all(r1, rows, teach, pts_xyz, joint_path, straight, dev)


if __name__ == "__main__":
    main()
