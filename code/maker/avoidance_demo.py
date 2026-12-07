#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 07 篇《避障：超声波+红外不撞墙》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  超声波测距：声速与温度修正，回波时间→距离
  实验 2  中位值滤波：怎么滤掉偶然的尖峰误读
  实验 3  避障状态机：按距离决策 前进/减速/转向/脱困
  实验 4  超声波 vs 红外：两种传感器的盲区与适用

只用 numpy / matplotlib。运行：
    python3 avoidance_demo.py          # 打印全部数字
    python3 avoidance_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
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
FIGDIR = "/workspace/robotics-blog/maker-tutorial/07-obstacle-avoidance/figs"


# ============================================================
# 实验 1：超声波测距
# ============================================================
def sound_speed(temp_c):
    """声速 m/s，随温度变化。"""
    return 331.3 + 0.606 * temp_c


def echo_to_distance(echo_us, temp_c=20):
    """回波高电平时间 µs → 距离 cm（往返除以2）。"""
    v = sound_speed(temp_c)
    return v * echo_us * 1e-6 / 2 * 100


def exp_ultrasonic():
    print("=" * 70)
    print("实验 1  超声波测距：距离 = 声速 × 回波时间 / 2")
    print("=" * 70)
    print("声速随温度：")
    for t in [0, 10, 20, 25, 30, 40]:
        print(f"  {t:>3}°C → {sound_speed(t):.1f} m/s")
    print("-" * 70)
    print(f"{'回波µs':>8}{'20°C距离cm':>12}{'30°C距离cm':>12}   误差cm")
    print("-" * 70)
    rows = []
    for us in [588, 1176, 2940, 5880, 11760]:
        d20 = echo_to_distance(us, 20)
        d30 = echo_to_distance(us, 30)
        print(f"{us:>8}{d20:>12.1f}{d30:>12.1f}{d30-d20:>9.1f}")
        rows.append((us, d20, d30))
    print("-" * 70)
    print("要点：20°C 声速 343.4m/s，回波 588µs 对应 10cm；"
          "温度从 20→30°C 声速变快，同回波算出的距离偏大约 3%，精度要求高时要温度补偿。")
    return rows


# ============================================================
# 实验 2：中位值滤波
# ============================================================
def median_filter(seq, k=5):
    """滑动中值滤波，窗口 k（奇数）。"""
    out = []
    half = k // 2
    for i in range(len(seq)):
        lo, hi = max(0, i - half), min(len(seq), i + half + 1)
        out.append(float(np.median(seq[lo:hi])))
    return out


def mean_filter(seq, k=5):
    out = []
    half = k // 2
    for i in range(len(seq)):
        lo, hi = max(0, i - half), min(len(seq), i + half + 1)
        out.append(float(np.mean(seq[lo:hi])))
    return out


def exp_filter():
    print("=" * 70)
    print("实验 2  中位值滤波：滤掉偶然尖峰")
    print("=" * 70)
    # 模拟：真实距离 30cm，混两个尖峰（0 和 200）
    raw = [30, 31, 30, 29, 30, 0, 30, 31, 30, 200, 29, 30, 31, 30, 29]
    med = median_filter(raw, 5)
    avg = mean_filter(raw, 5)
    print(f"{'序号':>4}{'原始cm':>8}{'中值滤波':>10}{'均值滤波':>10}")
    print("-" * 70)
    for i in range(len(raw)):
        print(f"{i:>4}{raw[i]:>8}{med[i]:>10.1f}{avg[i]:>10.1f}")
    print("-" * 70)
    print("看尖峰位置（序号5=0cm，序号9=200cm）：中值滤波把尖峰完全压掉，"
          "均值滤波却被拉偏——这就是避障要选中值的原因：偶尔的误读不能误导转向。")
    err_med = np.mean([abs(m - 30) for m in med])
    err_avg = np.mean([abs(a - 30) for a in avg])
    print(f"相对真实 30cm 的平均误差：中值 {err_med:.2f}cm，均值 {err_avg:.2f}cm")
    return raw, med, avg


# ============================================================
# 实验 3：避障状态机
# ============================================================
SAFE_DIST = 40     # 安全距离 cm
WARN_DIST = 25     # 减速距离 cm
DANGER_DIST = 12   # 危险距离 cm


def decide(dist):
    """按前方距离决定状态与动作。"""
    if dist >= SAFE_DIST:
        return "CRUISE", "全速前进", 0.4, 0.0
    elif dist >= WARN_DIST:
        return "SLOW", "减速前进", 0.2, 0.0
    elif dist >= DANGER_DIST:
        return "TURN", "原地转向找路", 0.0, 2.5
    else:
        return "BACK", "后退脱困", -0.2, 0.0


def exp_state_machine():
    print("=" * 70)
    print("实验 3  避障状态机（安全40 / 减速25 / 危险12 cm）")
    print("=" * 70)
    print(f"{'距离cm':>8}{'状态':<10}{'动作':<14}{'v':>7}{'ω':>7}")
    print("-" * 70)
    rows = []
    for d in [100, 60, 40, 35, 25, 20, 12, 8, 3]:
        st, act, v, w = decide(d)
        print(f"{d:>8}{st:<10}{act:<14}{v:>7.2f}{w:>7.2f}")
        rows.append((d, st, v, w))
    print("-" * 70)
    print("状态机把'距离'这个连续量，离散成四个明确动作：够远就冲、"
          "接近就慢、很近就转、贴脸就退。这样行为可预测、好调试。")
    return rows


# ============================================================
# 实验 4：超声波 vs 红外
# ============================================================
def exp_sensors():
    print("=" * 70)
    print("实验 4  超声波 vs 红外测距对比")
    print("=" * 70)
    data = [
        ("HC-SR04 超声波", "2～400cm", "约15°", "受角度/软材质影响", "便宜,测距远"),
        ("红外 红外测距", "10～80cm", "窄", "受光照/颜色影响", "便宜,响应快"),
        ("ToF 激光(VL53L0X)", "3～200cm", "窄", "受强光影响", "精度高,贵"),
    ]
    print(f"{'传感器':<20}{'量程':<12}{'波束角':<10}{'弱点':<22}{'特点'}")
    print("-" * 70)
    for name, rng, ang, weak, feat in data:
        print(f"{name:<20}{rng:<12}{ang:<10}{weak:<22}{feat}")
    print("-" * 70)
    print("结论：入门用 HC-SR04（便宜、量程够）；反光/软材质场景补一个红外；"
          "要精度和体积用 ToF。多传感器融合能取长补短。")
    return data


# ============================================================
# 绘图
# ============================================================
def plot_all(ultra_rows, filter_data, sm_rows, sensors):
    import os
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：声速温度曲线 + 回波测距 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    temps = np.linspace(-10, 40, 100)
    speeds = [sound_speed(t) for t in temps]
    ax1.plot(temps, speeds, lw=2.5, color=BLUE)
    ax1.plot(20, sound_speed(20), "o", color=RED, ms=8)
    ax1.text(20, sound_speed(20) + 1, "20°C: 343.4m/s", fontproperties=_FONT,
             color=RED, fontsize=9, ha="center")
    ax1.set_xlabel("温度 °C", fontproperties=_FONT)
    ax1.set_ylabel("声速 m/s", fontproperties=_FONT)
    ax1.set_title("声速随温度变化", fontproperties=_FONT)

    us = [r[0] for r in ultra_rows]
    d20 = [r[1] for r in ultra_rows]
    d30 = [r[2] for r in ultra_rows]
    ax2.plot(us, d20, "o-", lw=2.5, color=GREEN, label="20°C")
    ax2.plot(us, d30, "s--", lw=2, color=ORANGE, label="30°C")
    ax2.set_xlabel("回波时间 µs", fontproperties=_FONT)
    ax2.set_ylabel("距离 cm", fontproperties=_FONT)
    ax2.set_title("回波时间 → 距离", fontproperties=_FONT)
    ax2.legend(prop=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig07-01-ultrasonic-temp.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：中位值 vs 均值滤波 ----
    fig, ax = plt.subplots(figsize=(10, 4.6))
    raw, med, avg = filter_data
    idx = list(range(len(raw)))
    ax.plot(idx, raw, "o:", color="#9ca3af", label="原始（含尖峰）", alpha=0.8)
    ax.plot(idx, med, "s-", lw=2.5, color=GREEN, label="中值滤波")
    ax.plot(idx, avg, "^--", lw=2, color=RED, label="均值滤波")
    ax.axhline(30, color=BLUE, ls=":", lw=1.5, label="真实 30cm")
    ax.set_xlabel("采样序号", fontproperties=_FONT)
    ax.set_ylabel("距离 cm", fontproperties=_FONT)
    ax.set_title("中值滤波滤掉尖峰，均值滤波被拉偏", fontproperties=_FONT)
    ax.legend(prop=_FONT, fontsize=9)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig07-02-median-filter.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：避障状态机 ----
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(10, 6), sharex=True)
    dists = [r[0] for r in sm_rows]
    vs = [r[2] for r in sm_rows]
    ws = [r[3] for r in sm_rows]
    ax.step(dists, vs, where="post", lw=2.5, color=BLUE)
    ax.axhline(0, color="#111827", lw=0.8)
    ax.set_ylabel("线速度 v (m/s)", fontproperties=_FONT)
    ax.set_title("避障状态机：距离 → 动作", fontproperties=_FONT)
    ax2.step(dists, ws, where="post", lw=2.5, color=ORANGE)
    ax2.axhline(0, color="#111827", lw=0.8)
    ax2.set_xlabel("前方距离 cm（越往右越近）", fontproperties=_FONT)
    ax2.set_ylabel("角速度 ω (rad/s)", fontproperties=_FONT)
    # 标注阈值
    for ax_ in [ax, ax2]:
        for d, label in [(SAFE_DIST, "安全40"), (WARN_DIST, "减速25"), (DANGER_DIST, "危险12")]:
            ax_.axvline(d, color="#9ca3af", ls="--", lw=1)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig07-03-state-machine.png", dpi=150)
    plt.close(fig)
    print("已生成 figs/fig07-01/02/03 三张图")


def main():
    ultra_rows = exp_ultrasonic()
    print()
    filter_data = exp_filter()
    print()
    sm_rows = exp_state_machine()
    print()
    sensors = exp_sensors()
    if "--plot" in sys.argv:
        print()
        plot_all(ultra_rows, filter_data, sm_rows, sensors)


if __name__ == "__main__":
    main()
