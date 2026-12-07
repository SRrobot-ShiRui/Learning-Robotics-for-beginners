#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 02 篇《电路基本功：电源、面包板与万用表》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  限流电阻怎么算：不同供电电压 / 不同颜色 LED 需要的 R
  实验 2  分压电路：把 5V 传感器信号降到 ESP32 GPIO 安全范围
  实验 3  锂电池放电曲线：电压与剩余电量的对应关系
  实验 4  万用表档位：电压档并联 vs 电流档串联，误用的后果

只用 numpy / matplotlib。运行：
    python3 circuit_basics_demo.py          # 打印全部数字
    python3 circuit_basics_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

# ---- CJK 字体：优先 Noto Sans CJK，避免方框 ----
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
FIGDIR = "/workspace/robotics-blog/maker-tutorial/02-circuit-basics/figs"

# E12 标准电阻系列（取最接近且不小于计算值的档位，保证电流不超标）
E12 = [10, 12, 15, 18, 22, 27, 33, 39, 47, 56, 68, 82, 100, 120, 150, 180, 220, 270, 330, 470]


def nearest_up(r_calc):
    """取 E12 里 >= 计算值的最小值；没有则取最大档。"""
    for r in E12:
        if r >= r_calc:
            return r
    return E12[-1]


# ============================================================
# 实验 1：限流电阻
# ============================================================
# LED 颜色 -> 典型正向压降 Vf (V)
LED_VF = {"红色": 2.0, "绿色": 2.2, "蓝色": 3.0, "白色": 3.0}
TARGET_IF_MA = 20  # 目标电流 20 mA


def exp_resistor():
    print("=" * 70)
    print("实验 1  限流电阻计算  R = (Vcc - Vf) / If , If = 20 mA")
    print("=" * 70)
    print(f"{'LED':<6}{'Vf(V)':>8}{'5V计算Ω':>10}{'E12Ω':>8}{'5V实流mA':>10}"
          f"{'3V3计算Ω':>10}{'E12Ω':>8}{'3V3实流mA':>11}")
    print("-" * 70)
    rows = []
    for color, vf in LED_VF.items():
        r5 = (5.0 - vf) / (TARGET_IF_MA / 1000.0)
        e5 = nearest_up(r5)
        i5 = (5.0 - vf) / e5 * 1000
        r33 = (3.3 - vf) / (TARGET_IF_MA / 1000.0)
        e33 = nearest_up(r33)
        i33 = (3.3 - vf) / e33 * 1000
        print(f"{color:<6}{vf:>8.1f}{r5:>10.0f}{e5:>8}{i5:>10.1f}"
              f"{r33:>10.0f}{e33:>8}{i33:>11.1f}")
        rows.append((color, vf, e5, i5, e33, i33))
    print("-" * 70)
    print("读法：5V 供电时红色 LED 需 150Ω，实流 20.0 mA；"
          "3.3V 供电蓝色只剩 0.3V 压降余量，15Ω 就会让电流偏大，余量很小。")
    return rows


# ============================================================
# 实验 2：分压电路
# ============================================================
def divider(vin, r1, r2):
    """Vout = Vin * R2/(R1+R2)。r1 接 Vin 侧，r2 接 GND 侧。"""
    return vin * r2 / (r1 + r2)


def exp_divider():
    print("=" * 70)
    print("实验 2  分压：把 5V 信号降到 ESP32 GPIO / ADC 安全范围")
    print("=" * 70)
    print("ESP32 的 GPIO 与 ADC 只能容忍 0～3.3V；直接接 5V 有过压风险。")
    print(f"{'R1(kΩ)':>8}{'R2(kΩ)':>8}{'分压比':>10}{'Vin=5V→Vout':>14}{'对3.3V':>10}")
    print("-" * 70)
    combos = [(1, 2), (2, 2), (2, 3.3), (3.3, 4.7), (10, 10)]
    rows = []
    for r1, r2 in combos:
        ratio = r2 / (r1 + r2)
        vout = divider(5.0, r1, r2)
        status = "安全" if vout <= 3.3 else "超压!"
        print(f"{r1:>8}{r2:>8}{ratio:>10.3f}{vout:>14.3f}{status:>10}")
        rows.append((r1, r2, ratio, vout, status))
    print("-" * 70)
    print("结论：1k/2k 分出 3.33V 仍略超 3.3V；2k/3.3k 得 3.113V 才安全。")
    # ADC 量化：12 位 0～4095 对应 0～3.3V
    v_adc = divider(5.0, 2, 3.3)
    code = round(v_adc / 3.3 * 4095)
    print(f"2k/3.3k 输出 {v_adc:.3f}V，接 12 位 ADC（0～4095）读数约 {code}。")
    return rows, v_adc, code


# ============================================================
# 实验 3：锂电池放电曲线
# ============================================================
def liion_soc(v):
    """18650 电压→剩余电量(SOC) 的近似分段线性映射。"""
    # (电压, SOC)：满 4.2V=100%，标称 3.7V≈50%，截止 3.0V=0%
    pts = [(3.0, 0.0), (3.5, 10.0), (3.6, 25.0), (3.7, 50.0),
           (3.85, 75.0), (4.0, 90.0), (4.2, 100.0)]
    vs = [p[0] for p in pts]
    return float(np.interp(v, vs, [p[1] for p in pts]))


def exp_battery():
    print("=" * 70)
    print("实验 3  18650 锂电池：电压与剩余电量(SOC)")
    print("=" * 70)
    print(f"{'电压(V)':>8}{'SOC(%)':>9}   说明")
    print("-" * 70)
    for v, note in [(4.2, "满电"), (4.0, ""), (3.85, ""), (3.7, "标称"),
                    (3.6, ""), (3.5, "快没电"), (3.3, "欠压"), (3.0, "截止")]:
        print(f"{v:>8.2f}{liion_soc(v):>9.0f}   {note}")
    print("-" * 70)
    print("要点：3.7V 标称只对应约 50% 电量；3.5V 以下陡降，"
          "靠电压估电量在低压段误差大。ESP32 板载 LDO 还要再压降，欠压时先牺牲射频。")
    return [(v, liion_soc(v)) for v in np.linspace(3.0, 4.2, 25)]


# ============================================================
# 实验 4：万用表档位
# ============================================================
def exp_multimeter():
    print("=" * 70)
    print("实验 4  万用表档位：并联测压 vs 串联测流")
    print("=" * 70)
    r_volt = 10e6      # 电压档内阻典型 10 MΩ
    r_amp = 1.0        # 电流档内阻典型 ~1 Ω
    v_supply = 5.0
    i_parallel_volt = v_supply / r_volt
    i_parallel_amp = v_supply / r_amp
    print(f"电压档内阻 {r_volt/1e6:.0f} MΩ：并联在 5V 上分流 {i_parallel_volt*1e6:.2f} µA（几乎不影响电路）")
    print(f"电流档内阻 {r_amp:.0f} Ω：若误并联在 5V 上分流 {i_parallel_amp:.0f} A（短路！烧保险/烧表）")
    print("正确测流：把表串联进回路，让电流流过表；正确测压：把表并联在两点之间。")
    print("-" * 70)
    # 限流电阻上串表测流：5V 红 LED + 150Ω
    i_series = (5.0 - 2.0) / 150.0
    print(f"实测红 LED+150Ω 回路：串入电流档读数 {(5.0-2.0)/150*1000:.1f} mA（与实验 1 的 20 mA 一致）")
    return {"r_volt": r_volt, "r_amp": r_amp, "i_bad": i_parallel_amp, "i_series_ma": i_series * 1000}


# ============================================================
# 绘图
# ============================================================
def plot_all(res_rows, div_rows, bat_rows, mm):
    import os
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：限流电阻 + LED V-I 曲线 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    colors = [RED, GREEN, BLUE, "#111827"]
    names = [r[0] for r in res_rows]
    r5 = [r[2] for r in res_rows]
    x = np.arange(len(names))
    ax1.bar(x - 0.18, r5, 0.36, color=BLUE, label="5V 供电 E12 阻值")
    i33 = [r[5] for r in res_rows]
    ax2v = ax1.twinx()
    ax2v.plot(x + 0.18, i33, "o-", color=ORANGE, lw=2, label="3.3V 实流 mA")
    ax1.set_xticks(x)
    ax1.set_xticklabels(names, fontproperties=_FONT)
    ax1.set_ylabel("限流电阻 Ω", fontproperties=_FONT)
    ax2v.set_ylabel("3.3V 实流 mA", fontproperties=_FONT, color=ORANGE)
    ax1.set_title("不同颜色 LED 的限流电阻（5V / If=20mA）", fontproperties=_FONT)
    h1, l1 = ax1.get_legend_handles_labels()
    h2, l2 = ax2v.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", prop=_FONT, fontsize=8)

    # LED V-I 曲线（示意：超过 Vf 后电流陡升）
    v = np.linspace(1.5, 3.4, 200)
    for (color, vf, c) in zip(names, [r[1] for r in res_rows], colors):
        i = (v - vf) * 120
        ax2.plot(v, i, lw=2, color=c, label=f"{color} Vf={vf:.1f}V")
    ax2.set_ylim(0, 60)
    ax2.axvline(3.3, color=PURPLE, ls="--", lw=1.5)
    ax2.text(3.28, 45, "GPIO 3.3V 上限", fontproperties=_FONT, color=PURPLE,
             ha="right", fontsize=9)
    ax2.set_xlabel("LED 两端电压 V", fontproperties=_FONT)
    ax2.set_ylabel("电流 mA", fontproperties=_FONT)
    ax2.set_title("LED 伏安特性：过 Vf 后电流陡升", fontproperties=_FONT)
    ax2.legend(prop=_FONT, fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig02-01-resistor-and-vi.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：分压电路示意 + 分压比 ----
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4.6),
                                  gridspec_kw={"width_ratios": [1, 1.15]})
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_title("分压电路：5V 降到 GPIO 安全区", fontproperties=_FONT)
    # 画 Vin -> R1 -> 节点 -> R2 -> GND
    ax.plot([1, 3], [8, 8], color=BLUE, lw=2)
    ax.text(0.6, 8, "5V", fontproperties=_FONT, color=BLUE, fontsize=11, ha="right")
    # R1 方块
    ax.add_patch(FancyBboxPatch((3, 6.8), 1.4, 2.4, boxstyle="round,pad=0.05",
                                fc="#dbeafe", ec=BLUE, lw=2))
    ax.text(3.7, 8, "R1", fontproperties=_FONT, ha="center", va="center")
    ax.plot([4.4, 6], [8, 8], color=BLUE, lw=2)
    # 输出节点
    ax.plot(6, 8, "o", ms=8, color=RED)
    ax.add_patch(FancyArrowPatch((6, 8), (9, 8), arrowstyle="->", color=RED, lw=2))
    ax.text(9.3, 8, "Vout\n→GPIO", fontproperties=_FONT, color=RED, fontsize=10, va="center")
    # R2
    ax.plot([6, 6], [8, 6.8], color=BLUE, lw=2)
    ax.add_patch(FancyBboxPatch((5.3, 4.4), 1.4, 2.4, boxstyle="round,pad=0.05",
                                fc="#dbeafe", ec=BLUE, lw=2))
    ax.text(6, 5.6, "R2", fontproperties=_FONT, ha="center", va="center")
    ax.plot([6, 6], [4.4, 3], color=BLUE, lw=2)
    ax.plot([4.6, 7.4], [3, 3], color="#111827", lw=2)
    ax.plot([5.6, 6.4, 6], [3.5, 3.5, 3], color="#111827", lw=1.5)
    ax.text(6, 2.2, "GND", fontproperties=_FONT, ha="center", fontsize=10)
    ax.text(5, 9.4, "Vout = Vin × R2/(R1+R2)", fontproperties=_FONT,
            ha="center", fontsize=11, color=PURPLE)

    labels = [f"{r[0]}k/{r[1]}k" for r in div_rows]
    vouts = [r[3] for r in div_rows]
    cols = [GREEN if r[4] == "安全" else RED for r in div_rows]
    ax2.barh(range(len(labels)), vouts, color=cols)
    ax2.axvline(3.3, color=PURPLE, ls="--", lw=1.5)
    ax2.text(3.32, len(labels) - 0.5, "3.3V 上限", fontproperties=_FONT,
             color=PURPLE, fontsize=9)
    ax2.set_yticks(range(len(labels)))
    ax2.set_yticklabels(labels, fontproperties=_FONT)
    ax2.set_xlabel("分压后 Vout (V)", fontproperties=_FONT)
    ax2.set_title("不同 R1/R2 的输出（绿=安全 红=超压）", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig02-02-divider-and-breadboard.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：锂电池放电曲线 + 万用表档位对比 ----
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    vs = [r[0] for r in bat_rows]
    socs = [r[1] for r in bat_rows]
    ax.plot(vs, socs, lw=2.5, color=GREEN)
    ax.fill_between(vs, socs, alpha=0.12, color=GREEN)
    ax.axvline(3.7, color=ORANGE, ls="--", lw=1.5)
    ax.plot(3.7, 50, "o", color=ORANGE, ms=8)
    ax.text(3.7, 55, "3.7V≈50%", fontproperties=_FONT, color=ORANGE, fontsize=10, ha="center")
    ax.set_xlabel("电池电压 V", fontproperties=_FONT)
    ax.set_ylabel("剩余电量 SOC %", fontproperties=_FONT)
    ax.set_title("18650 放电：电压估电量", fontproperties=_FONT)
    ax.set_xlim(3.0, 4.2)

    # 万用表误用对比（对数轴）
    cats = ["电压档并联\n(正确)", "电流档串联\n(正确)", "电流档并联\n(误用!)"]
    currents = [5 / mm["r_volt"] * 1000, mm["i_series_ma"], mm["i_bad"] * 1000]
    cols = [GREEN, GREEN, RED]
    bars = ax2.bar(cats, currents, color=cols)
    ax2.set_yscale("log")
    ax2.set_ylabel("流过表的电流 mA (对数轴)", fontproperties=_FONT)
    ax2.set_title("万用表档位：误并联电流档=短路", fontproperties=_FONT)
    for b, val in zip(bars, currents):
        ax2.text(b.get_x() + b.get_width() / 2, val,
                 f"{val:.3g} mA", ha="center", va="bottom", fontproperties=_FONT, fontsize=9)
    ax2.set_xticks(range(len(cats)))
    ax2.set_xticklabels(cats, fontproperties=_FONT, fontsize=9)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig02-03-battery-and-multimeter.png", dpi=150)
    plt.close(fig)
    print("已生成 figs/fig02-01/02/03 三张图")


def main():
    res_rows = exp_resistor()
    print()
    div_rows, v_adc, code = exp_divider()
    print()
    bat_rows = exp_battery()
    print()
    mm = exp_multimeter()
    if "--plot" in sys.argv:
        print()
        plot_all(res_rows, div_rows, bat_rows, mm)


if __name__ == "__main__":
    main()
