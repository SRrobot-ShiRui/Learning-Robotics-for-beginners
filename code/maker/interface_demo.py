#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 12 篇《模块化接口设计》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  孔位标准化：为什么 20mm 网格 + M3 是黄金组合
  实验 2  接口 pin 分配：一个 6pin 接口如何同时供电+通信+扩展
  实验 3  扩展槽位规划：3 层堆叠时每层高度与承重
  实验 4  标准化收益：模块化 vs 重新设计的装配时间对比

只用 numpy / matplotlib。运行：
    python3 interface_demo.py          # 打印全部数字
    python3 interface_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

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


def exp1():
    print("=" * 70)
    print("实验 1  孔位标准化：20mm 网格 + M3 的黄金组合")
    print("-" * 70)
    pitch = 20                          # 孔距 20mm
    m3_hole = 3.2                       # M3 通孔直径 3.2mm
    margin = (pitch - m3_hole) / 2
    print(f"孔距 {pitch}mm，M3 通孔 {m3_hole}mm → 边缘余量 {margin:.1f}mm")
    # 一块 60×40mm 板能排多少孔
    nx = 60 // pitch + 1
    ny = 40 // pitch + 1
    print(f"60×40mm 板：{nx}×{ny} = {nx*ny} 个标准孔位")
    print("要点：孔距统一，任何模块都能用同样的孔位装上去，不用重新打孔。")
    return pitch, nx, ny


def exp2():
    print("=" * 70)
    print("实验 2  接口 pin 分配：6pin 同时供电+通信+扩展")
    print("-" * 70)
    pins = [
        ("1", "VCC 5V",  "供电", 2.0),
        ("2", "GND",     "地",  2.0),
        ("3", "SDA",     "I2C", 0.3),
        ("4", "SCL",     "I2C", 0.3),
        ("5", "GPIO/INT","中断", 0.2),
        ("6", "NC",      "预留", 0.0),
    ]
    total = sum(p[3] for p in pins)
    print(f"{'pin':<4}{'信号':<12}{'用途':<8}{'峰值电流(A)'}")
    for n, sig, use, cur in pins:
        print(f"{n:<4}{sig:<12}{use:<8}{cur:.1f}")
    print(f"总峰值电流 {total:.1f}A，5V 供电需 ≥{total:.0f}A 电源")
    print("要点：电源/地放两端、通信集中、留 NC 扩展——一个接口搞定多种需求。")
    return pins


def exp3():
    print("=" * 70)
    print("实验 3  扩展槽位规划：3 层堆叠的高度与承重")
    print("-" * 70)
    layers = [
        ("底层 底盘驱动", 25, 180),
        ("中层 主控+电源", 20, 120),
        ("顶层 传感器",  18, 80),
    ]
    total_h = sum(l[1] for l in layers)
    total_w = sum(l[2] for l in layers)
    print(f"{'层':<16}{'高度(mm)':<10}{'重量(g)'}")
    cum = 0.0
    cog_moment = 0.0
    for name, h, w in layers:
        center_h = cum + h / 2          # 该层中心离地高度
        cog_moment += center_h * w
        cum += h
        print(f"{name:<16}{h:<10}{w}")
    cog = cog_moment / total_w
    print(f"总高 {total_h}mm，总重 {total_w}g")
    print(f"重心高度 {cog:.1f}mm（各层中心按重量加权；越低越稳）")
    print("要点：重的东西放底层、立柱支撑、层间留散热空间——结构稳定靠规划。")
    return layers


def exp4():
    print("=" * 70)
    print("实验 4  标准化收益：模块化 vs 每次重新设计")
    print("-" * 70)
    # 做一个新功能，模块化只需插模块，非模块化要重新设计装配
    tasks = ["机械打孔", "接线", "写代码", "调试", "装配"]
    modular = [0, 5, 30, 20, 10]        # 分钟：模块已标准化，省去打孔
    ad_hoc = [40, 25, 45, 40, 25]       # 分钟：每次从头来
    m_total, a_total = sum(modular), sum(ad_hoc)
    print(f"{'任务':<10}{'模块化(min)':<14}{'重新设计(min)'}")
    for t, m, a in zip(tasks, modular, ad_hoc):
        print(f"{t:<10}{m:<14}{a}")
    print(f"合计：模块化 {m_total}min vs 重新设计 {a_total}min，省时 {(1-m_total/a_total)*100:.0f}%")
    print("要点：前期定好接口规范，后面每个新功能都是'插上去'而非'重做一遍'。")
    return tasks, modular, ad_hoc


def plot_exp1(pitch, nx, ny):
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.add_patch(Rectangle((0, 0), 60, 40, fill=False, lw=2, color=BLUE))
    for i in range(nx):
        for j in range(ny):
            ax.plot(i*pitch, j*pitch, "o", color=GREEN, ms=8)
    ax.set_xlim(-5, 65); ax.set_ylim(-5, 45)
    ax.set_aspect("equal")
    ax.set_xlabel("x (mm)", fontproperties=_FONT)
    ax.set_ylabel("y (mm)", fontproperties=_FONT)
    ax.set_title(f"20mm 网格孔位：60×40mm 板共 {nx*ny} 孔", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig12-01-hole-grid.png", dpi=150)
    print("已生成 fig12-01-hole-grid.png")


def plot_exp2(pins):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    names = [f"{p[0]}:{p[1]}" for p in pins]
    curs = [p[3] for p in pins]
    colors = [ORANGE if c > 1 else BLUE for c in curs]
    ax.bar(names, curs, color=colors, width=0.6)
    ax.set_ylabel("峰值电流 (A)", fontproperties=_FONT)
    ax.set_title("6pin 接口：供电与信号分配", fontproperties=_FONT)
    ax.tick_params(axis="x", labelsize=8)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig12-02-pin-assignment.png", dpi=150)
    print("已生成 fig12-02-pin-assignment.png")


def plot_exp4(tasks, modular, ad_hoc):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(tasks))
    ax.bar(x - 0.18, modular, 0.36, color=GREEN, label="模块化")
    ax.bar(x + 0.18, ad_hoc, 0.36, color=RED, label="重新设计")
    ax.set_xticks(x)
    ax.set_xticklabels(tasks, fontproperties=_FONT)
    ax.set_ylabel("耗时 (min)", fontproperties=_FONT)
    ax.set_title("标准化收益：每个新功能省时 60%", fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig12-03-modular-benefit.png", dpi=150)
    print("已生成 fig12-03-modular-benefit.png")


if __name__ == "__main__":
    exp1()
    pins = exp2()
    exp3()
    tasks, modular, ad_hoc = exp4()
    if "--plot" in sys.argv:
        print("-" * 70)
        plot_exp1(20, 4, 3)
        plot_exp2(pins)
        plot_exp4(tasks, modular, ad_hoc)
