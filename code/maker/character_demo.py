#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 16 篇《角色设计：先画人设再动螺丝刀》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  功能→外形映射：六个功能需求怎么翻译成外形约束
  实验 2  三视图尺寸：一个角色的正/侧/顶视图主尺寸与比例
  实验 3  配色分区：功能分区与配色占比
  实验 4  体型选型：三种体型的高宽比与稳定性

只用 numpy / matplotlib。运行：
    python3 character_demo.py          # 打印全部数字
    python3 character_demo.py --plot   # 额外生成 figs/ 下三张图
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


# ============ 实验 1：功能→外形映射 ============
def exp1():
    print("=" * 70)
    print("实验 1  功能需求 → 外形约束（六条映射）")
    print("-" * 70)
    mappings = [
        ("头部摄像头要看得远", "头部抬高 15cm，前倾 10°"),
        ("底盘要过 2cm 坎", "轮径 ≥ 8cm，离地间隙 3cm"),
        ("要能端杯子", "双臂 4 自由度，肩高 25cm"),
        ("电池续航 2 小时", "躯干容积 ≥ 1500cm³"),
        ("要让人一眼看懂朝向", "正面加 LED 眼，配色前亮后暗"),
        ("要方便拆装维护", "模块化卡扣，螺丝外露 8 处"),
    ]
    for func, shape in mappings:
        print(f"  {func:<16} → {shape}")
    print("要点：先写功能清单，再逐条翻译成外形约束——外形是功能逼出来的，"
          "不是先画好看再塞功能。")
    return mappings


# ============ 实验 2：三视图尺寸 ============
def exp2():
    print("=" * 70)
    print("实验 2  角色三视图主尺寸（单位 cm）")
    print("-" * 70)
    dims = dict(总高=42, 头宽=14, 肩宽=22, 躯干高=18, 底盘宽=20, 底盘长=26)
    for k, v in dims.items():
        print(f"  {k:<8} {v:>3} cm")
    ratio = dims["总高"] / dims["底盘宽"]
    print(f"高宽比 = {dims['总高']}/{dims['底盘宽']} = {ratio:.2f}")
    print("要点：高宽比 2:1 是类人机器人的常见比例——太高易倒，太矮不像人。"
          "三视图先定总高和底盘，再分配头躯干比例。")
    return dims


# ============ 实验 3：配色分区 ============
def exp3():
    print("=" * 70)
    print("实验 3  功能分区与配色占比")
    print("-" * 70)
    # 按表面积估算各区占比
    zones = [("头部", 0.15, "科技蓝"), ("躯干", 0.35, "白色"),
             ("双臂", 0.20, "橙色"), ("底盘", 0.25, "深灰"),
             ("装饰LED", 0.05, "青色")]
    total = sum(z[1] for z in zones)
    print(f"占比合计 = {total:.2f}")
    for name, frac, color in zones:
        print(f"  {name:<8} {frac*100:4.0f}%  {color}")
    print("要点：主色(白)占 35% 定基调，功能色(橙臂/蓝头)标模块，点缀色(青LED)<5% 提神。"
          "配色遵循 60-30-10 法则的变体。")
    return zones


# ============ 实验 4：体型选型 ============
def stability_margin(com_height, base_half_width):
    """倾覆稳定裕度：底座半宽 / 重心高度，越大越稳。"""
    return base_half_width / com_height


def exp4():
    print("=" * 70)
    print("实验 4  三种体型的稳定性对比")
    print("-" * 70)
    # 名称, 总高cm, 底盘半宽cm, 重心高cm
    types = [("矮胖型", 30, 15, 12), ("标准型", 42, 10, 20), ("高瘦型", 55, 7, 30)]
    rows = []
    for name, h, half, com in types:
        margin = stability_margin(com, half)
        tilt = np.degrees(np.arctan(margin))     # 临界倾角
        rows.append((name, h, half, com, margin, tilt))
        print(f"{name:<8} 高{h:>2}cm 半宽{half:>2}cm 重心{com:>2}cm → "
              f"稳定裕度 {margin:.2f}，临界倾角 {tilt:.1f}°")
    print("要点：矮胖型临界倾角 51° 最稳，高瘦型只有 13° 一碰就倒。"
          "要稳就把底盘做宽、重心压低。")
    return rows


# ============ 绘图 ============
def plot_all(mappings, dims, zones, rows4):
    os.makedirs(FIGDIR, exist_ok=True)

    # 图 1：功能→外形映射桑基式对照表
    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.axis("off")
    funcs = [m[0] for m in mappings]
    shapes = [m[1] for m in mappings]
    y = np.linspace(0.85, 0.05, len(mappings))
    for yi, f, s in zip(y, funcs, shapes):
        ax.text(0.02, yi, f, transform=ax.transAxes, fontproperties=_FONT,
                fontsize=10, va="center", color="#2E86AB")
        ax.text(0.48, yi, "→", transform=ax.transAxes, fontsize=16,
                va="center", color="#A23B72")
        ax.text(0.56, yi, s, transform=ax.transAxes, fontproperties=_FONT,
                fontsize=10, va="center", color="#333333")
    ax.text(0.02, 0.94, "功能需求", transform=ax.transAxes, fontproperties=_FONT,
            fontsize=12, weight="bold", color="#2E86AB")
    ax.text(0.56, 0.94, "外形约束", transform=ax.transAxes, fontproperties=_FONT,
            fontsize=12, weight="bold", color="#333333")
    ax.set_title("先写功能，再逼出外形", fontproperties=_FONT, fontsize=14, pad=28)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig16-01-function-to-form.png", dpi=150)
    plt.close(fig)

    # 图 2：三视图尺寸示意
    fig, axes = plt.subplots(1, 3, figsize=(11, 4.5))
    # 正视图
    ax = axes[0]
    ax.add_patch(plt.Rectangle((-7, 0), 14, 12, fill=False, ec="#2E86AB", lw=2))  # 头
    ax.add_patch(plt.Rectangle((-11, -18), 22, 18, fill=False, ec="#A23B72", lw=2))  # 躯干
    ax.add_patch(plt.Rectangle((-10, -24), 20, 6, fill=False, ec="#F18F01", lw=2))  # 底盘
    ax.set_title("正视图\n头14 肩22 底20", fontproperties=_FONT, fontsize=10)
    ax.set_xlim(-16, 16); ax.set_ylim(-28, 16); ax.set_aspect("equal"); ax.axis("off")
    # 侧视图
    ax = axes[1]
    ax.add_patch(plt.Rectangle((-7, 0), 14, 12, fill=False, ec="#2E86AB", lw=2))
    ax.add_patch(plt.Rectangle((-8, -18), 16, 18, fill=False, ec="#A23B72", lw=2))
    ax.add_patch(plt.Rectangle((-13, -24), 26, 6, fill=False, ec="#F18F01", lw=2))
    ax.set_title("侧视图\n底盘长26", fontproperties=_FONT, fontsize=10)
    ax.set_xlim(-18, 18); ax.set_ylim(-28, 16); ax.set_aspect("equal"); ax.axis("off")
    # 顶视图
    ax = axes[2]
    ax.add_patch(plt.Rectangle((-10, -13), 20, 26, fill=False, ec="#F18F01", lw=2))
    ax.plot(0, 0, "o", color="#A23B72", ms=10)
    ax.text(0, -2, "重心", fontproperties=_FONT, ha="center", fontsize=9)
    ax.set_title("顶视图\n20×26", fontproperties=_FONT, fontsize=10)
    ax.set_xlim(-16, 16); ax.set_ylim(-18, 18); ax.set_aspect("equal"); ax.axis("off")
    fig.suptitle("角色三视图主尺寸（cm）", fontproperties=_FONT, fontsize=13)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig16-02-three-views.png", dpi=150)
    plt.close(fig)

    # 图 3：配色分区饼图 + 体型稳定性
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.5))
    labels = [f"{z[0]} {z[1]*100:.0f}%" for z in zones]
    sizes = [z[1] for z in zones]
    colors = ["#2E86AB", "#E0E0E0", "#F18F01", "#555555", "#00BCD4"]
    ax1.pie(sizes, labels=labels, colors=colors, startangle=90,
            textprops={"fontproperties": _FONT, "fontsize": 9})
    ax1.set_title("配色分区占比", fontproperties=_FONT)
    names = [r[0] for r in rows4]
    tilts = [r[5] for r in rows4]
    bars = ax2.bar(names, tilts, color=["#3B8C3B", "#F18F01", "#A23B72"])
    for b, t in zip(bars, tilts):
        ax2.text(b.get_x() + b.get_width() / 2, t + 1, f"{t:.0f}°",
                 ha="center", fontproperties=_FONT, fontsize=10)
    ax2.set_ylabel("临界倾角 (°)", fontproperties=_FONT)
    ax2.set_title("体型稳定性", fontproperties=_FONT)
    ax2.set_ylim(0, 60)
    for lab in ax2.get_xticklabels():
        lab.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig16-03-color-and-stability.png", dpi=150)
    plt.close(fig)

    print("已生成 3 张配图于:", os.path.abspath(FIGDIR))


def main():
    mappings = exp1()
    dims = exp2()
    zones = exp3()
    rows4 = exp4()
    if "--plot" in sys.argv:
        plot_all(mappings, dims, zones, rows4)


if __name__ == "__main__":
    main()
