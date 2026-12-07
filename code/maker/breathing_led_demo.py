#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 01 篇《开工准备》配套可运行脚本。

把三件事变成可核对的数字：
  实验 1  三档 BOM（￥150 / ￥350 / ￥600）逐项成本与合计
  实验 2  呼吸灯的呼吸周期怎么由 fadeAmount 与延时决定
  实验 3  PWM 占空比到人眼感知亮度（gamma）与闪烁融合频率

只用 numpy / matplotlib。运行：
    python3 breathing_led_demo.py          # 打印全部数字
    python3 breathing_led_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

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

BLUE, RED, GREEN, ORANGE = "#2563eb", "#dc2626", "#059669", "#ea580c"
FIGDIR = "/workspace/robotics-blog/maker-tutorial/01-getting-started/figs"


# ============================================================
# 实验 1：三档 BOM
# ============================================================
# (品名, 极简档单价, 标准档单价, 进阶档单价)  单位为元；数量为 1 的逐项列出
BOM = [
    ("ESP32 DevKit 开发板",   25,  25,  35),   # 进阶档换带 PSRAM 的型号
    ("面包板 + 杜邦线",        14,  14,  14),
    ("LED + 限流电阻",          3,   3,   3),
    ("Micro-USB 数据线",        8,   8,   8),
    ("供电（电池盒/充电宝）",   20,  35,  60),
    ("TB6612 电机驱动",          0,  12,  12),
    ("直流减速电机 ×2",          0,  40,  40),
    ("舵机 SG90 ×2",             0,  20,  20),
    ("差速底盘结构件",           0,  45,  90),   # 进阶档用 3D 打印件
    ("万用表",                   0,   0,  90),
    ("内六角/螺丝刀工具组",      0,  45,  45),
    ("备用件与耗材缓冲",        20,  40,  60),
]


def exp_bom():
    print("=" * 66)
    print("实验 1  三档 BOM 逐项成本（元）")
    print("=" * 66)
    tiers = ["极简", "标准", "进阶"]
    totals = [0, 0, 0]
    print(f"{'品名':<24}{'极简':>8}{'标准':>8}{'进阶':>8}")
    print("-" * 66)
    for name, a, b, c in BOM:
        print(f"{name:<24}{a:>8}{b:>8}{c:>8}")
        totals[0] += a
        totals[1] += b
        totals[2] += c
    print("-" * 66)
    print(f"{'合计':<24}{totals[0]:>8}{totals[1]:>8}{totals[2]:>8}")
    print(f"{'预算上限':<24}{'150':>8}{'350':>8}{'600':>8}")
    print("注：合计为按单价逐项累加的实算值，均落在各自预算上限内；"
          "预留了浮动空间给价格波动与升级。")
    # 分项聚合（用于堆叠柱状图）
    groups = {
        "主控与线材": ["ESP32 DevKit 开发板", "Micro-USB 数据线", "面包板 + 杜邦线"],
        "供电": ["供电（电池盒/充电宝）"],
        "执行器": ["TB6612 电机驱动", "直流减速电机 ×2", "舵机 SG90 ×2"],
        "结构": ["差速底盘结构件", "LED + 限流电阻"],
        "工具与备用": ["万用表", "内六角/螺丝刀工具组", "备用件与耗材缓冲"],
    }
    idx = {n: i for i, (n, *_) in enumerate(BOM)}
    agg = {t: [] for t in range(3)}
    for g, names in groups.items():
        for t in range(3):
            agg[t].append(sum(BOM[idx[n]][t + 1] for n in names))
    return totals, agg, list(groups.keys())


# ============================================================
# 实验 2：呼吸周期
# ============================================================
def exp_breath():
    print()
    print("=" * 66)
    print("实验 2  呼吸周期：由 fadeAmount 与循环延时决定")
    print("=" * 66)
    # Arduino Fade 例程：brightness 0..255，每步 ±fadeAmount，到边界反向
    # 单程步数 = 255 / fadeAmount（须整除才好分析），完整周期 = 2 × 单程
    print(f"{'fadeAmount':>12}{'单程步数':>12}{'延时ms':>10}"
          f"{'单程s':>10}{'完整周期s':>12}{'频率Hz':>10}")
    print("-" * 66)
    rows = []
    for step, delay in [(1, 30), (5, 30), (5, 20), (9, 20), (15, 15)]:
        one_way_steps = 255 / step
        one_way_s = one_way_steps * delay / 1000.0
        period_s = 2 * one_way_s
        freq = 1.0 / period_s
        rows.append((step, delay, one_way_steps, one_way_s, period_s, freq))
        print(f"{step:>12}{one_way_steps:>12.0f}{delay:>10}"
              f"{one_way_s:>10.2f}{period_s:>12.2f}{freq:>10.3f}")
    # 默认 Arduino Fade：step=5, delay=30ms
    default = [r for r in rows if r[0] == 5 and r[1] == 30][0]
    print("-" * 66)
    print(f"Arduino Fade 默认（step=5, delay=30ms）：完整周期 {default[4]:.2f} s，"
          f"频率 {default[5]:.3f} Hz —— 接近人一次平缓呼吸（约 0.25 Hz）")
    return rows


# ============================================================
# 实验 3：PWM 占空比 → 感知亮度 与 闪烁融合
# ============================================================
def duty_to_perceived(duty_norm, gamma=2.2):
    """人眼感知亮度近似与物理光通量的 1/2.2 次幂相关；
    这里把 LED 电流(∝占空比)经 gamma 映射到感知亮度。"""
    return np.clip(duty_norm, 0, 1) ** gamma


def exp_pwm():
    print()
    print("=" * 66)
    print("实验 3  PWM 占空比 → 感知亮度（gamma 2.2）与闪烁融合")
    print("=" * 66)
    bits = 8
    levels = 2 ** bits          # ESP32 LEDC 8 位：256 级
    print(f"LEDC {bits} 位分辨率 → {levels} 级占空比（0～{levels - 1}）")
    print(f"{'占空比档':>10}{'占空比%':>12}{'物理光通量':>12}{'感知亮度':>12}")
    print("-" * 66)
    samples = [0, 32, 64, 128, 192, 224, 255]
    for d in samples:
        dn = d / (levels - 1)
        per = duty_to_perceived(dn)
        print(f"{d:>10}{dn * 100:>11.1f}%{dn:>12.3f}{per:>12.3f}")
    print("-" * 66)
    print("关键直觉：50% 占空比（档 128）物理光通量 0.500，"
          f"人眼感知却只有 {duty_to_perceived(128 / 255):.3f}。")
    print("所以呼吸灯直接用线性占空比，视觉上会『前半段几乎不亮、后半段突然变亮』。")
    # 闪烁融合：PWM 频率 vs 人眼临界融合频率 ~60 Hz
    print()
    print("PWM 频率与闪烁融合（人眼临界融合频率约 60 Hz）：")
    print(f"{'频率Hz':>10}{'周期ms':>12}{'是否可见闪烁':>16}")
    print("-" * 66)
    fuse_rows = []
    for f in [100, 500, 1000, 5000, 20000]:
        period_ms = 1000.0 / f
        visible = "可见闪烁" if f < 60 else "不可见（平滑）"
        fuse_rows.append((f, period_ms, visible))
        print(f"{f:>10}{period_ms:>12.3f}{visible:>16}")
    print("-" * 66)
    print("Arduino analogWrite 默认 PWM 约 490 Hz（Uno）/ ESP32 LEDC 可配到 5 kHz，"
          "都远高于 60 Hz，所以看不到闪烁，只看到亮度变化。")
    return levels, samples, fuse_rows


# ============================================================
# 绘图
# ============================================================
def plot_all(totals, agg, groups, breath_rows, levels, pwm_samples, fuse_rows):
    import os
    os.makedirs(FIGDIR, exist_ok=True)
    colors = [BLUE, GREEN, ORANGE, RED, "#7c3aed"]
    tiers = ["极简", "标准", "进阶"]

    # 图 1：三档 BOM 堆叠柱状
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(3)
    bottom = np.zeros(3)
    for gi, g in enumerate(groups):
        # agg 按档位存（agg[t] = 该档 5 个分项的金额），这里要按分项跨 3 档取值
        vals = np.array([agg[t][gi] for t in range(3)], dtype=float)
        ax.bar(x, vals, bottom=bottom, label=g, color=colors[gi % len(colors)],
               edgecolor="white", width=0.6)
        for xi, (v, b) in enumerate(zip(vals, bottom)):
            if v >= 15:
                ax.text(xi, b + v / 2, f"{int(v)}", ha="center", va="center",
                        color="white", fontsize=9, fontweight="bold")
        bottom += vals
    for xi, t in enumerate(totals):
        ax.text(xi, t + 12, f"合计 ￥{t}", ha="center", va="bottom",
                fontproperties=_FONT, fontsize=11, color="#1f2937")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{t}档" for t in tiers], fontproperties=_FONT, fontsize=12)
    ax.set_ylabel("成本（元）", fontproperties=_FONT, fontsize=11)
    ax.set_title("三档 BOM：钱花在哪里", fontproperties=_FONT, fontsize=14, fontweight="bold")
    ax.set_ylim(0, max(totals) * 1.18)
    leg = ax.legend(prop=_FONT, loc="upper left", fontsize=10)
    ax.grid(axis="y", alpha=0.25)
    for lbl in ax.get_yticklabels():
        lbl.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig01-01-bom-budget.png", dpi=150)
    plt.close(fig)

    # 图 2：呼吸灯占空比正弦包络 + gamma 感知亮度
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    t = np.linspace(0, 6.1, 600)                 # 两个呼吸周期（默认 3.05 s）
    period = breath_rows[1][4]                    # step=5,delay=30ms 的完整周期
    # 用三角波模拟线性 fade（Arduino Fade 是线性三角，不是正弦）
    phase = (t % period) / period
    duty = np.where(phase < 0.5, phase * 2, 2 - phase * 2)   # 0→1→0 三角
    per = duty_to_perceived(duty)
    ax1.plot(t, duty, color=BLUE, linewidth=2.2, label="占空比（物理）")
    ax1.plot(t, per, color=RED, linewidth=2.2, label="感知亮度（gamma 2.2）")
    ax1.set_xlabel("时间 (s)", fontproperties=_FONT, fontsize=11)
    ax1.set_ylabel("归一化 0～1", fontproperties=_FONT, fontsize=11)
    ax1.set_title("线性占空比 ≠ 线性视觉亮度", fontproperties=_FONT, fontsize=13, fontweight="bold")
    ax1.legend(prop=_FONT, fontsize=10, loc="upper right")
    ax1.grid(alpha=0.25)
    ax1.set_xlim(0, 6.1)
    for lbl in ax1.get_xticklabels() + ax1.get_yticklabels():
        lbl.set_fontproperties(_FONT)

    dn = np.linspace(0, 1, 300)
    ax2.plot(dn * 100, dn, color="#9ca3af", linewidth=1.6, linestyle="--", label="物理光通量（线性）")
    ax2.plot(dn * 100, duty_to_perceived(dn), color=RED, linewidth=2.4, label="感知亮度（gamma 2.2）")
    for d in pwm_samples:
        dn0 = d / (levels - 1)
        ax2.plot(dn0 * 100, duty_to_perceived(dn0), "o", color=ORANGE, markersize=6)
    ax2.annotate("50% 占空比\n感知仅 0.218", xy=(50, duty_to_perceived(128 / 255)),
                 xytext=(60, 0.45), fontproperties=_FONT, fontsize=10, color="#7c2d12",
                 arrowprops=dict(arrowstyle="->", color="#7c2d12", lw=1.2))
    ax2.set_xlabel("占空比 (%)", fontproperties=_FONT, fontsize=11)
    ax2.set_ylabel("归一化亮度", fontproperties=_FONT, fontsize=11)
    ax2.set_title("gamma 曲线：中段变化最明显", fontproperties=_FONT, fontsize=13, fontweight="bold")
    ax2.legend(prop=_FONT, fontsize=10, loc="lower right")
    ax2.grid(alpha=0.25)
    for lbl in ax2.get_xticklabels() + ax2.get_yticklabels():
        lbl.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig01-02-breathing-and-gamma.png", dpi=150)
    plt.close(fig)

    # 图 3：最小可动系统方框图 + PWM 频率标尺
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8),
                                   gridspec_kw={"width_ratios": [1.3, 1]})
    ax1.axis("off")
    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 10)
    boxes = [
        (3.5, 8.2, "电脑 USB", "#dbeafe"),
        (3.5, 5.8, "ESP32 DevKit", "#bfdbfe"),
        (3.5, 3.4, "GPIO 引脚", "#dbeafe"),
        (3.5, 1.0, "LED + 电阻", "#fee2e2"),
    ]
    from matplotlib.patches import FancyBboxPatch
    for (x0, y0, txt, fc) in boxes:
        ax1.add_patch(FancyBboxPatch((x0 - 1.8, y0 - 0.6), 3.6, 1.2,
                                     boxstyle="round,pad=0.02,rounding_size=0.18",
                                     facecolor=fc, edgecolor="#475569", lw=1.4))
        ax1.text(x0, y0, txt, ha="center", va="center", fontproperties=_FONT,
                 fontsize=11, fontweight="bold", color="#1e293b")
    for y0 in [7.6, 5.2, 2.8]:
        ax1.annotate("", xy=(3.5, y0 - 0.5), xytext=(3.5, y0 + 0.5),
                     arrowprops=dict(arrowstyle="->", color=BLUE, lw=2))
    ax1.text(6.2, 5.8, "① 烧录程序\n② 下发指令\n③ 点亮/呼吸",
             ha="left", va="center", fontproperties=_FONT, fontsize=10.5, color="#475569",
             linespacing=1.6)
    ax1.set_title("最小可动系统：一条指令链路", fontproperties=_FONT, fontsize=13, fontweight="bold")

    freqs = [r[0] for r in fuse_rows]
    periods = [r[1] for r in fuse_rows]
    ypos = np.arange(len(freqs))
    cols = [RED if f < 60 else GREEN for f in freqs]
    ax2.barh(ypos, periods, color=cols, alpha=0.85, height=0.6)
    ax2.set_yticks(ypos)
    ax2.set_yticklabels([f"{f} Hz" for f in freqs], fontproperties=_FONT, fontsize=10)
    ax2.axvline(1000 / 60, color=ORANGE, linestyle="--", linewidth=1.8)
    ax2.text(1000 / 60 + 0.02, len(freqs) - 0.6, "60 Hz 融合线\n≈16.7 ms",
             fontproperties=_FONT, fontsize=9, color="#7c2d12")
    ax2.set_xlabel("PWM 周期 (ms)", fontproperties=_FONT, fontsize=11)
    ax2.set_title("频率越高周期越短，越看不到闪烁", fontproperties=_FONT, fontsize=13, fontweight="bold")
    ax2.grid(axis="x", alpha=0.25)
    ax2.invert_yaxis()
    for lbl in ax2.get_xticklabels():
        lbl.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig01-03-minimal-system-and-pwm.png", dpi=150)
    plt.close(fig)
    print(f"\n三张图已生成到 {FIGDIR}")


if __name__ == "__main__":
    totals, agg, groups = exp_bom()
    breath_rows = exp_breath()
    levels, pwm_samples, fuse_rows = exp_pwm()
    if "--plot" in sys.argv:
        plot_all(totals, agg, groups, breath_rows, levels, pwm_samples, fuse_rows)
