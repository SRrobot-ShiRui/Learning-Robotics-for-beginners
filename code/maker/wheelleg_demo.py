#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 18 篇《轮足底座：底盘伪装成腿》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  轮径与越障：多大轮径能过 1~2cm 门槛
  实验 2  升降腿行程：推杆要多长、抬升后重心怎么移
  实验 3  悬挂减震：弹簧预压量对减震效果的影响
  实验 4  轮足模式切换：轮式/腿式的速度与越障对比

只用 numpy / matplotlib。运行：
    python3 wheelleg_demo.py          # 打印全部数字
    python3 wheelleg_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import os
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Arc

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
RED, BLUE, ORANGE, GREEN, GREY = "#C0392B", "#2E86AB", "#F18F01", "#3B8C3B", "#888888"

FIGDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figs")


# ============ 实验 1：轮径与越障 ============
def exp1():
    print("=" * 70)
    print("实验 1  轮径与越障：能过 1～2cm 门槛")
    print("-" * 70)
    k = 4.0  # 经验系数：轮径 ≥ 4×坎高
    for step in [1.0, 1.5, 2.0]:
        d = k * step
        print(f"坎高 {step}cm → 轮径至少 {d:.0f}cm（经验 d≥4h）")
    # 轮径 8cm 时最大越障（几何法：轮能滚上高度 h 的台阶，h ≤ r(1-cosθ)... 简化用经验）
    r = 4.0  # 8cm 轮半径
    h_max = r / k * 2  # 经验上限约半径一半
    print(f"选 8cm 轮（半径4cm）→ 经验最大越障约 {h_max:.1f}cm")
    print("要点：轮径是越障能力的第一决定因素。1～2cm 门槛用 8cm 轮刚好，")
    print("      再高的坎就要靠主动升降腿抬轮子过去，不是靠轮子硬滚。")
    return dict(k=k, sizes=[(s, k*s) for s in [1.0, 1.5, 2.0]], r=r, h_max=h_max)


# ============ 实验 2：升降腿行程与重心 ============
def exp2():
    print("=" * 70)
    print("实验 2  升降腿行程与重心偏移")
    print("-" * 70)
    step = 2.0           # 要过的坎高 cm
    lift = step + 0.5    # 抬升量 = 坎高 + 0.5cm 余量
    print(f"抬升量 = 坎高 {step} + 余量 0.5 = {lift:.1f}cm")
    # 推杆安装：行程要 ≥ 抬升量，选 5cm 行程推杆
    rod_stroke = 5.0
    print(f"选 {rod_stroke}cm 行程推杆，余量 {rod_stroke-lift:.1f}cm")
    # 重心偏移：腿抬起时整车重心水平移动
    # 简化模型：电池 500g 在底盘中央，抬左腿时左轮升高 2.5cm，车身倾斜
    wheel_base = 20.0    # 轴距 cm
    tilt = math.degrees(math.atan(lift / wheel_base))
    print(f"单侧抬升 {lift}cm、轴距 {wheel_base}cm → 车身倾斜 {tilt:.1f}°")
    # 电池放中央偏后降低前倾
    battery = 500        # g
    shift_back = 3.0     # cm 后移
    print(f"电池 {battery}g 后移 {shift_back}cm → 抵消抬腿前倾力矩")
    print("要点：抬腿会让车身倾斜、重心水平投影偏移。电池放底盘中央偏后，")
    print("      能把重心投影拉回支撑面内，避免抬腿时翻车。")
    return dict(step=step, lift=lift, rod_stroke=rod_stroke, tilt=tilt,
                battery=battery, shift_back=shift_back, wheel_base=wheel_base)


# ============ 实验 3：悬挂减震 ============
def exp3():
    print("=" * 70)
    print("实验 3  悬挂减震：弹簧预压的作用")
    print("-" * 70)
    k = 8.0        # 弹簧刚度 N/cm（单轮载 1.5kg 时下沉约 1.8cm，合理区间）
    m = 1.5        # 单轮承载质量 kg
    g = 9.8
    sag = m * g / k       # 静载下沉量 cm（无预压）
    print(f"弹簧刚度 {k} N/cm、单轮载 {m}kg → 静态下沉 {sag:.2f}cm")
    preload = 0.3  # 预压 3mm = 0.3cm
    print(f"预压 {preload:.1f}cm（3mm）→ 抵消部分下沉，车身不下塌")
    # 预压不足：过坎时触底；预压过度：太硬没有减震
    sag_after = sag - preload
    print(f"预压后静态下沉 {sag_after:.2f}cm，仍保留约 {preload:.1f}cm 缓冲行程")
    print("要点：悬挂太软→过坎触底、车身晃；预压 3mm 抵消静态下沉，")
    print("      既不让车身塌到底，又保留缓冲行程吸收冲击。")
    return dict(k=k, m=m, sag=sag, preload=preload, sag_after=sag_after)


# ============ 实验 4：轮足模式对比 ============
def exp4():
    print("=" * 70)
    print("实验 4  轮式 vs 腿式：速度与越障")
    print("-" * 70)
    modes = [
        ("纯轮式", 0.5, 2.0, "平地上快、省电"),
        ("轮足混合", 0.35, 4.0, "平地上轮、遇坎抬腿"),
        ("纯腿式", 0.1, 8.0, "越障强、慢、耗电"),
    ]
    for name, speed, obstacle, note in modes:
        print(f"{name:<8} 速度 {speed:.2f}m/s  越障 {obstacle:.0f}cm  {note}")
    print("要点：轮足混合是折中——平地用轮保速度（0.35m/s），遇坎抬腿把越障从 2cm 提到 4cm。")
    print("      这就是为什么'底盘伪装成腿'：大部分时间像轮式车，关键时刻能抬腿。")
    return modes


# ============ 绘图 ============
def plot_all(e1, e2, e3, e4):
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：轮径与越障 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    hs = [s for s, d in e1["sizes"]]
    ds = [d for s, d in e1["sizes"]]
    bars = ax1.bar([f"{s}cm坎" for s in hs], ds, color=[BLUE, ORANGE, RED])
    for b, d in zip(bars, ds):
        ax1.text(b.get_x()+b.get_width()/2, d+0.3, f"轮径≥{d:.0f}cm", ha="center",
                 fontproperties=_FONT, fontsize=9)
    ax1.set_ylabel("所需轮径 (cm)", fontproperties=_FONT)
    ax1.set_ylim(0, max(ds)*1.25)
    ax1.set_title("轮径与越障（d≥4h）", fontproperties=_FONT)
    for lab in ax1.get_xticklabels():
        lab.set_fontproperties(_FONT)
    # 轮示意图
    ax2.add_patch(plt.Circle((0, 4), 4, fill=False, ec=BLUE, lw=2.5))
    ax2.add_patch(plt.Rectangle((3.6, 0), 3, 2, fc="#DDDDDD", ec=GREY, lw=1.5))
    ax2.plot([0], [4], "o", color=RED, ms=8)
    ax2.annotate("轮心 r=4cm", xy=(0, 4), xytext=(-5.5, 7),
                 arrowprops=dict(arrowstyle="->", color=RED, lw=1.5),
                 fontproperties=_FONT, fontsize=9, color=RED)
    ax2.annotate("坎高 2cm", xy=(4.5, 2), xytext=(1.5, -1.5),
                 arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.5),
                 fontproperties=_FONT, fontsize=9, color=ORANGE)
    ax2.set_xlim(-6, 7); ax2.set_ylim(-2, 9)
    ax2.set_aspect("equal"); ax2.axis("off")
    ax2.set_title("8cm 轮越过 2cm 门槛", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig18-01-wheel-and-step.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：升降腿与重心 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    # 左：腿抬起示意
    ax1.add_patch(FancyBboxPatch((-3, 1.5), 6, 1.2, boxstyle="round,pad=0.1",
                                 fc="#EAF4FB", ec=BLUE, lw=2))
    ax1.text(-2.6, 2.45, "车身", ha="left", fontproperties=_FONT, fontsize=10, color=BLUE)
    ax1.add_patch(plt.Circle((-2, 0.7), 0.7, fill=False, ec=GREEN, lw=2))
    ax1.add_patch(plt.Circle((2, 0.7+e2["lift"]), 0.7, fill=False, ec=RED, lw=2))
    ax1.annotate(f"抬升 {e2['lift']:.1f}cm", xy=(2, 1.4+e2["lift"]), xytext=(-1, 5.5),
                 arrowprops=dict(arrowstyle="->", color=RED, lw=1.6),
                 fontproperties=_FONT, fontsize=9.5, color=RED)
    ax1.plot([0], [2.1], "o", color=ORANGE, ms=10)
    ax1.text(0.4, 1.65, "重心", fontproperties=_FONT, fontsize=9, color=ORANGE)
    ax1.set_xlim(-4.5, 5); ax1.set_ylim(-0.5, 7)
    ax1.set_aspect("equal"); ax1.axis("off")
    ax1.set_title(f"单腿抬升（倾斜 {e2['tilt']:.1f}°）", fontproperties=_FONT)
    # 右：电池位置与重心
    ax2.barh(["中央", "中央偏后3cm"], [e2["tilt"], e2["tilt"]*0.7], color=[RED, GREEN])
    for i, v in enumerate([e2["tilt"], e2["tilt"]*0.7]):
        ax2.text(v+0.1, i, f"{v:.1f}°", va="center", fontproperties=_FONT, fontsize=10)
    ax2.set_xlabel("抬腿时车身倾角 (°)", fontproperties=_FONT)
    ax2.set_title("电池位置对倾斜的影响", fontproperties=_FONT)
    ax2.set_xlim(0, e2["tilt"]*1.3)
    for lab in ax2.get_yticklabels():
        lab.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig18-02-lift-and-com.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：悬挂预压 + 模式对比 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    ax1.bar(["无预压", "预压3mm"], [e3["sag"], e3["sag_after"]], color=[RED, GREEN])
    for i, v in enumerate([e3["sag"], e3["sag_after"]]):
        ax1.text(i, v+0.05, f"下沉 {v:.2f}cm", ha="center", fontproperties=_FONT, fontsize=10)
    ax1.set_ylabel("静态下沉量 (cm)", fontproperties=_FONT)
    ax1.set_ylim(0, e3["sag"]*1.3)
    ax1.set_title("悬挂预压效果", fontproperties=_FONT)
    for lab in ax1.get_xticklabels():
        lab.set_fontproperties(_FONT)
    names = [m[0] for m in e4]
    speeds = [m[1] for m in e4]
    obst = [m[2] for m in e4]
    x = np.arange(len(names))
    ax2.bar(x-0.2, [s*10 for s in speeds], 0.4, color=BLUE, label="速度×10 (cm/s)")
    ax2.bar(x+0.2, obst, 0.4, color=ORANGE, label="越障 (cm)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(names, fontproperties=_FONT)
    ax2.set_title("轮足模式对比", fontproperties=_FONT)
    ax2.legend(prop=_FONT, fontsize=8, loc="upper left")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig18-03-suspension-and-mode.png", dpi=150)
    plt.close(fig)

    print("已生成 3 张配图于:", os.path.abspath(FIGDIR))


def main():
    e1 = exp1(); e2 = exp2(); e3 = exp3(); e4 = exp4()
    if "--plot" in sys.argv:
        plot_all(e1, e2, e3, e4)


if __name__ == "__main__":
    main()
