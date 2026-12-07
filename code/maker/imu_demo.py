#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 09 篇《姿态感知：IMU 与不翻车》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  加速度计解算倾角：静止时 tan 关系，运动时有"假加速度"误差
  实验 2  陀螺仪积分：角速度积分成角度，但零偏造成漂移
  实验 3  互补滤波：低频信加速度计、高频信陀螺仪，融合出稳姿态
  实验 4  互补系数 alpha：多大信陀螺仪，对漂移与抖动的影响

只用 numpy / matplotlib。运行：
    python3 imu_demo.py          # 打印全部数字
    python3 imu_demo.py --plot   # 额外生成 figs/ 下三张图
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
# 全局字体族，确保 legend / tick 里的中文也不变方框
if _FONT is not None:
    plt.rcParams["font.family"] = _FONT.get_name()

BLUE, RED, GREEN, ORANGE, PURPLE = "#2563eb", "#dc2626", "#059669", "#ea580c", "#7c3aed"
FIGDIR = os.path.join(os.path.dirname(__file__), "..", "figs")

DT = 0.01          # 100Hz 采样
G = 9.81


def exp1():
    print("=" * 70)
    print("实验 1  加速度计解算倾角：tan 关系与运动假加速度")
    print("-" * 70)
    print("静止时 pitch = atan2(ax, az)；真值 30° 时应解出 30°。")
    # 理想静止
    ang = 30.0
    ax = G * np.sin(np.deg2rad(ang))
    az = G * np.cos(np.deg2rad(ang))
    pitch = np.rad2deg(np.arctan2(ax, az))
    print(f"理想静止: ax={ax:.3f}, az={az:.3f} → 解算 pitch={pitch:.2f}°")
    # 运动时叠加 2 m/s² 水平加速度（如小车突然加速）
    ax_move = ax + 2.0
    pitch_move = np.rad2deg(np.arctan2(ax_move, az))
    print(f"叠加 2m/s² 水平加速度: ax={ax_move:.3f} → 解算 pitch={pitch_move:.2f}°（真值仍是 30°）")
    print(f"假加速度造成误差 {pitch_move - ang:+.2f}° —— 这就是加速度计怕振动的原因。")
    return pitch, pitch_move


def gyro_integrate(t_end=10.0, bias=0.5, true_angle=None):
    """陀螺仪积分：角速度 = 真实角速度 + 零偏 bias，积分成角度。"""
    n = int(t_end / DT)
    t = np.linspace(0, t_end, n)
    if true_angle is None:
        true_angle = np.sin(0.5 * t) * 20          # 真实倾角在 ±20° 摆动
    gyro = np.gradient(true_angle, t) + bias       # 角速度 + 零偏
    angle = np.cumsum(gyro) * DT                    # 积分
    return t, true_angle, angle


def exp2():
    print("=" * 70)
    print("实验 2  陀螺仪积分漂移：零偏的破坏力")
    print("-" * 70)
    t, truth, angle = gyro_integrate()
    drift = angle[-1] - truth[-1]
    print(f"零偏 0.5°/s，积分 10s 后漂移 {drift:+.2f}°")
    print(f"半小时(1800s)理论漂移 ≈ {0.5*1800:.0f}° —— 陀螺仪必须靠加速度计纠偏。")
    print("要点：陀螺仪短期极准、长期会漂；加速度计长期准、短期怕振动。")
    return t, truth, angle


def complementary(bias=0.5, alpha=0.98, t_end=10.0):
    """互补滤波：angle = alpha*(angle+gyro*dt) + (1-alpha)*acc_angle。"""
    n = int(t_end / DT)
    t = np.linspace(0, t_end, n)
    truth = np.sin(0.5 * t) * 20
    gyro = np.gradient(truth, t) + bias
    # 加速度计角度：真值 + 高频振动噪声（用带限噪声模拟）
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 1.5, n)
    # 低通一点，模拟加速度计对振动的响应做平滑
    acc = truth + np.convolve(noise, np.ones(5)/5, mode="same")
    est = np.zeros(n)
    est[0] = acc[0]
    for k in range(1, n):
        est[k] = alpha * (est[k-1] + gyro[k] * DT) + (1 - alpha) * acc[k]
    return t, truth, est, acc


def exp3():
    print("=" * 70)
    print("实验 3  互补滤波：融合出既不漂也不抖的姿态")
    print("-" * 70)
    t, truth, angle = gyro_integrate()
    t2, truth2, est, acc = complementary()
    drift_err = np.abs(angle - truth).mean()
    fuse_err = np.abs(est - truth2).mean()
    print(f"纯陀螺仪 10s 平均误差: {drift_err:.2f}°")
    print(f"互补滤波 10s 平均误差: {fuse_err:.2f}°")
    print(f"互补滤波精度提升 {(1 - fuse_err/drift_err)*100:.0f}%")
    print("要点：高置信度给陀螺仪(alpha=0.98)，低频用加速度计拉回，兼顾短期与长期。")
    return t, truth, angle, t2, est, acc


def exp4():
    print("=" * 70)
    print("实验 4  互补系数 alpha：信谁多一点")
    print("-" * 70)
    rows = []
    for alpha in [0.90, 0.98, 0.999]:
        t, truth, est, acc = complementary(alpha=alpha)
        err = np.abs(est - truth).mean()
        # 抖动程度：估计值一阶差分的方差（越大越抖）
        jitter = np.std(np.diff(est))
        rows.append((alpha, err, jitter))
        print(f"alpha={alpha:<6}: 平均误差={err:.2f}°, 抖动(std)={jitter:.3f}°/步")
    print("要点：alpha 越大越信陀螺仪——更平滑但更依赖零偏校准；越小越信加速度计——抗漂但怕振动。")
    return rows


def plot_exp1(pitch, pitch_move):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    labels = ["静止真值", "理想解算", "运动假加速度"]
    vals = [30.0, pitch, pitch_move]
    colors = [BLUE, GREEN, RED]
    bars = ax.bar(labels, vals, color=colors, width=0.55)
    ax.axhline(30, ls="--", color="#94a3b8", label="真实倾角 30°")
    for b, v in zip(bars, vals):
        ax.text(b.get_x()+b.get_width()/2, v+0.4, f"{v:.1f}°",
                ha="center", fontproperties=_FONT, fontsize=10)
    ax.set_ylabel("解算倾角 (°)", fontproperties=_FONT)
    ax.set_title("加速度计：运动时会被假加速度骗到", fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig09-01-accel-tilt.png", dpi=150)
    print("已生成 fig09-01-accel-tilt.png")


def plot_exp2_exp3(t, truth, angle, est, acc):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(t, truth, lw=2, color=BLUE, label="真实倾角")
    ax.plot(t, angle, lw=1.5, color=RED, label="纯陀螺仪积分（漂移）")
    ax.plot(t, est, lw=2, color=GREEN, label="互补滤波（融合）")
    ax.set_xlabel("时间 (s)", fontproperties=_FONT)
    ax.set_ylabel("倾角 (°)", fontproperties=_FONT)
    ax.set_title("陀螺仪会漂，互补滤波拉回来", fontproperties=_FONT)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig09-02-gyro-drift-fusion.png", dpi=150)
    print("已生成 fig09-02-gyro-drift-fusion.png")


def plot_exp4(rows):
    fig, ax1 = plt.subplots(figsize=(7.5, 4.5))
    alphas = [str(r[0]) for r in rows]
    errs = [r[1] for r in rows]
    jitters = [r[2] for r in rows]
    x = np.arange(len(alphas))
    ax1.bar(x - 0.18, errs, 0.36, color=BLUE, label="平均误差(°)")
    ax2 = ax1.twinx()
    ax2.bar(x + 0.18, jitters, 0.36, color=ORANGE, label="抖动(°/步)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(alphas, fontproperties=_FONT)
    ax1.set_xlabel("互补系数 alpha", fontproperties=_FONT)
    ax1.set_ylabel("平均误差 (°)", fontproperties=_FONT, color=BLUE)
    ax2.set_ylabel("抖动 (°/步)", fontproperties=_FONT, color=ORANGE)
    ax1.set_title("alpha 越大越信陀螺仪", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig09-03-alpha-tradeoff.png", dpi=150)
    print("已生成 fig09-03-alpha-tradeoff.png")


if __name__ == "__main__":
    pitch, pitch_move = exp1()
    t, truth, angle = exp2()
    t_g, truth_g, angle_g, t2, est, acc = exp3()
    rows = exp4()
    if "--plot" in sys.argv:
        print("-" * 70)
        plot_exp1(pitch, pitch_move)
        plot_exp2_exp3(t, truth, angle, est, acc)
        plot_exp4(rows)
