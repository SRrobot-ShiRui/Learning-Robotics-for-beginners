#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 19 篇《躯干与骨架：把头手脚身装成整体》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  主梁选型：2020 铝型材 vs 3D 打印的强度/重量/成本
  实验 2  分层布局：底电池/中主控/上头臂的高度与重心
  实验 3  走线分离：电源线与数据线分侧的干扰衰减
  实验 4  散热估算：主控与电机的温升与散热面积

只用 numpy / matplotlib。运行：
    python3 torso_demo.py          # 打印全部数字
    python3 torso_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import os
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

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


# ============ 实验 1：主梁选型 ============
def exp1():
    print("=" * 70)
    print("实验 1  主梁选型：2020 铝型材 vs 3D 打印")
    print("-" * 70)
    # 抗弯刚度 ∝ E×I；简化对比表
    options = [
        ("2020 铝型材", 70, 0.45, 12, "强度高、易改、贵"),
        ("3D 打印 PLA", 3, 0.12, 3, "便宜、轻、易断"),
        ("3D 打印 PETG", 4, 0.14, 5, "韧性好、中等"),
    ]
    for name, E, I_kg, cost, note in options:
        rigidity = E * I_kg
        print(f"{name:<14} 相对刚度 {rigidity:>5.1f}  单位重 {I_kg:.2f}kg  成本¥{cost}  {note}")
    print("要点：2020 铝型材刚度是 PLA 的约 100 倍，承重主梁首选；")
    print("      PLA 只做轻载外壳/支架，别拿它当承重梁。")
    return options


# ============ 实验 2：分层布局与重心 ============
def exp2():
    print("=" * 70)
    print("实验 2  分层布局：底电池 / 中主控 / 上头臂")
    print("-" * 70)
    # (层, 质量g, 高度cm)
    layers = [("底-电池", 500, 4), ("中-主控", 150, 14), ("上-头臂", 300, 28)]
    total_m = sum(m for _, m, h in layers)
    com = sum(m*h for _, m, h in layers) / total_m
    print(f"总质量 {total_m}g，重心高度 = Σ(m×h)/Σm = {com:.1f}cm")
    # 底盘半宽 10cm 的临界倾角
    tilt = math.degrees(math.atan(10 / com))
    print(f"底盘半宽 10cm → 临界倾角 arctan(10/{com:.1f}) = {tilt:.1f}°")
    # 如果电池放上层
    layers_bad = [("底-主控", 150, 4), ("中-头臂", 300, 14), ("上-电池", 500, 28)]
    com_bad = sum(m*h for _, m, h in layers_bad) / total_m
    tilt_bad = math.degrees(math.atan(10 / com_bad))
    print(f"若电池放上层：重心 {com_bad:.1f}cm，临界倾角 {tilt_bad:.1f}°（更易翻）")
    print("要点：重的电池放底层压低重心，临界倾角从 26.8° 提到 37.2°——分层布局直接决定稳不稳。")
    return dict(layers=layers, total_m=total_m, com=com, tilt=tilt,
                com_bad=com_bad, tilt_bad=tilt_bad)


# ============ 实验 3：走线分离 ============
def exp3():
    print("=" * 70)
    print("实验 3  走线分离：电源线与数据线分侧的干扰")
    print("-" * 70)
    # 串扰经验模型：近场耦合随距离快速衰减，分侧走线实测约降一个数量级
    d_together = 0.2   # cm，绑一起
    d_separate = 5.0   # cm，分侧走
    atten = 10.0       # 经验：拉开到 5cm 并垂直交叉，噪声约降到 1/10
    noise_ratio = 1.0 / atten
    print(f"电源线/数据线间距 {d_together}cm（绑一起）vs {d_separate}cm（分侧）")
    print(f"经验：分侧走线并垂直交叉 → 串扰噪声约降到绑一起的 {noise_ratio*100:.0f}%")
    print(f"即衰减约 {atten:.0f} 倍（一个数量级）")
    print("要点：电机电源线是大电流、高噪声源，和编码器/摄像头数据线绑一起会串扰。")
    print("      分两侧走线、交叉时垂直交叉，能把干扰衰减一个数量级。")
    return dict(d_together=d_together, d_separate=d_separate,
                noise_ratio=noise_ratio, atten=1/noise_ratio)


# ============ 实验 4：散热估算 ============
def exp4():
    print("=" * 70)
    print("实验 4  散热估算：温升与散热面积")
    print("-" * 70)
    # 热平衡：温升 ΔT = P / (h×A)，h≈10 W/(m²·K) 自然对流
    # 面积按 PCB 铜箔+封装的等效散热面积估算（非裸片面积）
    h = 10.0       # W/(m²·K)
    sources = [
        ("主控 ESP32", 1.0, 0.004),   # 1W，等效散热面积 40cm²
        ("电机驱动 TB6612", 2.0, 0.004),
        ("稳压器", 1.5, 0.003),
    ]
    for name, P, A in sources:
        bare = P / (h * A)
        # 加散热片：面积扩大 5 倍
        with_heatsink = P / (h * A * 5)
        print(f"{name:<16} {P:.1f}W  无散热片温升 {bare:.0f}°C  → 加散热片 {with_heatsink:.0f}°C")
    print("要点：自然对流下温升可达数十度，必须加散热片/铜箔或贴金属外壳。")
    print("      温升超 40°C 要停机检查，长期高温会降频、缩短寿命。")
    return sources


# ============ 绘图 ============
def plot_all(e1, e2, e3, e4):
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：主梁选型 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    names = [o[0] for o in e1]
    rigid = [o[1]*o[2] for o in e1]
    bars = ax1.bar(names, rigid, color=[BLUE, ORANGE, GREEN])
    for b, v in zip(bars, rigid):
        ax1.text(b.get_x()+b.get_width()/2, v+2, f"{v:.0f}", ha="center",
                 fontproperties=_FONT, fontsize=9)
    ax1.set_ylabel("相对抗弯刚度", fontproperties=_FONT)
    ax1.set_title("主梁刚度对比", fontproperties=_FONT)
    for lab in ax1.get_xticklabels():
        lab.set_fontproperties(_FONT)
    # 分层布局示意
    ax2.add_patch(FancyBboxPatch((-3, 0), 6, 6, boxstyle="round,pad=0.1",
                                 fc="#F8F9FA", ec=GREY, lw=1.5))
    ax2.add_patch(FancyBboxPatch((-2.8, 0.3), 5.6, 3, fc="#E8F5E9", ec=GREEN, lw=1.5))
    ax2.text(0, 1.8, "底层：电池 500g", ha="center", fontproperties=_FONT, fontsize=10, color=GREEN)
    ax2.add_patch(FancyBboxPatch((-2.8, 3.5), 5.6, 1.5, fc="#EAF4FB", ec=BLUE, lw=1.5))
    ax2.text(0, 4.25, "中层：主控 150g", ha="center", fontproperties=_FONT, fontsize=10, color=BLUE)
    ax2.add_patch(FancyBboxPatch((-2.8, 5.2), 5.6, 0.7, fc="#FFF3E0", ec=ORANGE, lw=1.5))
    ax2.text(0, 5.55, "上层：头臂 300g", ha="center", fontproperties=_FONT, fontsize=9.5, color=ORANGE)
    ax2.plot([0], [e2["com"]*0.2], "o", color=RED, ms=12)
    ax2.text(0.3, e2["com"]*0.2, f"重心 {e2['com']:.0f}cm", fontproperties=_FONT, fontsize=9, color=RED)
    ax2.set_xlim(-3.5, 3.5); ax2.set_ylim(-0.5, 7)
    ax2.set_title(f"分层布局（临界倾角{e2['tilt']:.0f}°）", fontproperties=_FONT)
    ax2.axis("off")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig19-01-beam-and-layers.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：走线分离 + 重心对比 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    # 左：走线示意
    ax1.plot([-3, 3], [1, 1], color=RED, lw=4, label="电源线")
    ax1.plot([-3, 3], [0.8, 0.8], color=RED, lw=4, ls="--")
    ax1.plot([-3, 3], [-1, -1], color=BLUE, lw=2, label="数据线")
    ax1.annotate(f"绑一起：噪声基准", xy=(-2, 0.9), xytext=(-2.5, 2.5),
                 arrowprops=dict(arrowstyle="->", color=RED, lw=1.5),
                 fontproperties=_FONT, fontsize=9, color=RED)
    ax1.plot([-3, 3], [4, 4], color=RED, lw=4)
    ax1.plot([-3, 3], [-4, -4], color=BLUE, lw=2)
    ax1.annotate("分侧5cm：噪声降到1/10", xy=(-2, 4), xytext=(-3, 5.5),
                 arrowprops=dict(arrowstyle="->", color=GREEN, lw=1.5),
                 fontproperties=_FONT, fontsize=8.5, color=GREEN)
    ax1.set_xlim(-3.5, 3.5); ax1.set_ylim(-6, 6.5)
    ax1.set_aspect("equal"); ax1.axis("off")
    ax1.set_title("电源线/数据线分侧走", fontproperties=_FONT)
    ax1.legend(prop=_FONT, loc="lower right", fontsize=9)
    # 右：重心对比
    ax2.bar(["电池在底", "电池在上"], [e2["tilt"], e2["tilt_bad"]], color=[GREEN, RED])
    for i, v in enumerate([e2["tilt"], e2["tilt_bad"]]):
        ax2.text(i, v+0.5, f"{v:.0f}°", ha="center", fontproperties=_FONT, fontsize=10)
    ax2.set_ylabel("临界倾角 (°)", fontproperties=_FONT)
    ax2.set_ylim(0, max(e2["tilt"], e2["tilt_bad"])*1.3)
    ax2.set_title("电池位置对稳定性的影响", fontproperties=_FONT)
    for lab in ax2.get_xticklabels():
        lab.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig19-02-wiring-and-com.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：散热温升 + 接地螺柱 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    names4 = [s[0] for s in e4]
    bare = [s[1]/(10*s[2]) for s in e4]
    cooled = [s[1]/(10*s[2]*5) for s in e4]
    x = np.arange(len(names4))
    ax1.bar(x-0.2, bare, 0.4, color=RED, label="无散热片")
    ax1.bar(x+0.2, cooled, 0.4, color=GREEN, label="加散热片")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names4, fontproperties=_FONT, fontsize=9)
    ax1.set_ylabel("温升 (°C)", fontproperties=_FONT)
    ax1.set_title("发热元件温升估算", fontproperties=_FONT)
    ax1.legend(prop=_FONT, fontsize=9)
    # 右：接地/螺柱示意
    ax2.add_patch(FancyBboxPatch((-3, -2), 6, 4, boxstyle="round,pad=0.1",
                                 fc="#EAF4FB", ec=BLUE, lw=2))
    ax2.text(0, 0, "金属底板（接地）", ha="center", fontproperties=_FONT, fontsize=10, color=BLUE)
    for px, py in [(-2.5, 1.5), (2.5, 1.5), (-2.5, -1.5), (2.5, -1.5)]:
        ax2.plot(px, py, "o", color=ORANGE, ms=12)
    ax2.annotate("接地螺柱", xy=(2.5, 1.5), xytext=(0.5, 3),
                 arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.5),
                 fontproperties=_FONT, fontsize=9.5, color=ORANGE)
    ax2.set_xlim(-4, 4); ax2.set_ylim(-3, 4)
    ax2.set_aspect("equal"); ax2.axis("off")
    ax2.set_title("每层预留接地螺柱", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig19-03-heat-and-ground.png", dpi=150)
    plt.close(fig)

    print("已生成 3 张配图于:", os.path.abspath(FIGDIR))


def main():
    e1 = exp1(); e2 = exp2(); e3 = exp3(); e4 = exp4()
    if "--plot" in sys.argv:
        plot_all(e1, e2, e3, e4)


if __name__ == "__main__":
    main()
