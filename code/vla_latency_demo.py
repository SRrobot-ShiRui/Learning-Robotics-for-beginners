#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
第 23 篇配套代码：VLA 把动作切成 token 之后，延迟账单怎么算。

只依赖 numpy / matplotlib。全部数字来自本脚本实跑。

模型（参数均为便于核对的量级假设，不对应任何具体模型、机构或项目）：
  - 控制器以 F_EXEC=50 Hz 执行动作，一次推理吐出 H 步动作（action chunk）
  - 每个动作步有 D_ACT 维，每维一个 token；自回归解码每 token 耗时 T_TOK
  - 一次推理 = 视觉编码 + prefill + 解码 H*D_ACT 个 token + 传输
  - 每秒算力占用 = (F_EXEC/H) * 单次推理耗时
  - 第 k 步动作执行时，它依据的观测已过去 T_inf + k*dt 毫秒（陈旧时间）
  - 目标缓慢移动，陈旧时间换算出位置误差，再换算成抓取成功率

四组可复算的实验：
  1. 延迟账单拆解随 H 的变化，解码项如何变成主项。
  2. 每秒算力占用随 H 的下降，以及它给出的 H 下界（算力可行）。
  3. 陈旧时间 → 位置误差 → 抓取成功率，给出 H 的上界（精度可行）。
  4. 两边夹出来的可行窗口，以及翻倍 chunk 的边际收益递减。

运行：
  python3 vla_latency_demo.py
  python3 vla_latency_demo.py --plot
"""
import sys
from pathlib import Path

import numpy as np

FIG_DIR = Path(__file__).resolve().parent.parent / "figs"

F_EXEC = 50.0                 # 动作执行频率 Hz
DT_MS = 1000.0 / F_EXEC       # 每步 20 ms
T_ENC, T_PRE, T_TX = 15.0, 40.0, 5.0   # 视觉编码 / prefill / 传输，ms
T_TOK = 0.8                  # 每个动作 token 的解码耗时，ms
D_ACT = 7                    # 动作维度（6 关节 + 1 夹爪）
V_TARGET = 0.04              # 目标移动速度 m/s
TOL_MM = 12.0                # 抓取容差 mm
HS = [1, 2, 4, 5, 8, 12, 16, 24, 32, 48, 64]


def t_decode(H):
    """解码 H 步动作需要的 token 数与耗时。"""
    return T_TOK * H * D_ACT


def t_inf(H):
    """一次推理的端到端延迟 (ms)。"""
    return T_ENC + T_PRE + t_decode(H) + T_TX


def duty_pct(H):
    """每秒花在推理上的时间占比 (%)。100% 是算力天花板。"""
    return (F_EXEC / H) * t_inf(H) / 1000.0 * 100.0


def staleness_ms(H):
    """一个 chunk 内各步动作的平均陈旧时间 (ms)。"""
    return t_inf(H) + (H - 1) / 2.0 * DT_MS


def err_mm(H):
    """陈旧时间造成的位置误差 (mm)：目标匀速移动的一阶估计。"""
    return V_TARGET * (staleness_ms(H) / 1000.0) * 1000.0


def success(H):
    """抓取成功率：误差相对容差的高斯型衰减，仅用于演示量级关系。"""
    return float(np.exp(-((err_mm(H) / TOL_MM) ** 2)))


def exp1_bill():
    print("=" * 76)
    print("实验 1  延迟账单拆解（ms）：固定开销 + 随 H 线性增长的解码")
    print("=" * 76)
    print(f"  固定项：编码 {T_ENC:.0f} + prefill {T_PRE:.0f} + 传输 {T_TX:.0f} = "
          f"{T_ENC+T_PRE+T_TX:.0f} ms；解码 {T_TOK} ms/token × {D_ACT} 维 = "
          f"{T_TOK*D_ACT:.1f} ms/步")
    print(f"  {'H':>4} {'token数':>8} {'固定':>8} {'解码':>8} {'合计':>9} {'解码占比':>10}")
    for H in HS:
        dec = t_decode(H)
        tot = t_inf(H)
        print(f"  {H:4d} {H*D_ACT:8d} {T_ENC+T_PRE+T_TX:8.1f} {dec:8.1f} "
              f"{tot:9.1f} {dec/tot*100:9.1f}%")
    return None


def exp2_duty():
    print()
    print("=" * 76)
    print("实验 2  每秒算力占用：小 chunk 会把算力吃满")
    print("=" * 76)
    print(f"  执行 {F_EXEC:.0f} Hz，每执行 H 步推理一次 → 每秒推理 {F_EXEC:.0f}/H 次")
    feasible = []
    for H in HS:
        d = duty_pct(H)
        ok = "可行" if d <= 100.0 else "超算力"
        if d <= 100.0:
            feasible.append(H)
        print(f"  H={H:3d}  单次 {t_inf(H):7.1f} ms  每秒推理 {F_EXEC/H:6.2f} 次  "
              f"占用 {d:7.1f}%  {ok}")
    lo = min(feasible)
    print(f"  算力给出的下界：H >= {lo}（H={lo-1 if lo-1 in HS else '—'} 仍超 100%）")
    return lo


def exp3_staleness():
    print()
    print("=" * 76)
    print("实验 3  陈旧时间 → 位置误差 → 抓取成功率")
    print("=" * 76)
    print(f"  目标速度 {V_TARGET} m/s，抓取容差 ±{TOL_MM:.0f} mm")
    for H in HS:
        print(f"  H={H:3d}  平均陈旧 {staleness_ms(H):7.1f} ms  "
              f"位置误差 {err_mm(H):7.2f} mm  成功率 {success(H):6.3f}")
    hi = max([H for H in HS if success(H) >= 0.5])
    print(f"  成功率 >= 0.5 给出的上界：H <= {hi}")
    return hi


def exp4_window(lo, hi):
    print()
    print("=" * 76)
    print("实验 4  两边夹出来的可行窗口，与翻倍 chunk 的边际收益")
    print("=" * 76)
    win = [H for H in HS if lo <= H <= hi]
    if win:
        best = max(win, key=success)
        print(f"  算力下界 H>={lo}，精度上界 H<={hi} → 可行窗口 H ∈ {win}")
        print(f"  窗口内成功率最高的 chunk：H={best}，成功率 {success(best):.3f}，"
              f"算力占用 {duty_pct(best):.1f}%")
    else:
        print(f"  算力下界 H>={lo} 与精度上界 H<={hi} 无交集：这套参数下没有可行 chunk")
    print()
    print("  每翻一倍 chunk，每秒算力占用能省多少（边际收益递减）：")
    pairs = [(1, 2), (2, 4), (4, 8), (8, 16), (16, 32), (32, 64)]
    prev = None
    for a, b in pairs:
        d0, d1 = duty_pct(a), duty_pct(b)
        gain = d0 - d1
        ratio = "" if prev is None else f"  (上一档的 {gain/prev*100:.0f}%)"
        print(f"    H {a:2d}→{b:2d}   {d0:7.1f}% → {d1:7.1f}%   省 {gain:6.1f} pp{ratio}")
        prev = gain
    print("  固定开销被摊薄到接近 0 后，再加大 chunk 只会让动作更陈旧。")


def make_plots(lo, hi):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    cjk = [f.name for f in font_manager.fontManager.ttflist if "Noto Sans CJK" in f.name]
    plt.rcParams["font.sans-serif"] = cjk + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    ORANGE, BLUE, GREEN, RED, GREY = "#ea580c", "#2563eb", "#16a34a", "#dc2626", "#a8a29e"

    show = [1, 4, 8, 16, 32, 64]
    # 图 1：延迟账单堆叠 + 算力占用
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    x = np.arange(len(show))
    fixed = np.full(len(show), T_ENC + T_PRE + T_TX)
    dec = np.array([t_decode(H) for H in show])
    ax0.bar(x, fixed, width=0.6, color=BLUE, label="固定开销（编码+prefill+传输）")
    ax0.bar(x, dec, width=0.6, bottom=fixed, color=ORANGE, label="动作 token 解码")
    for i, H in enumerate(show):
        ax0.text(i, fixed[i] + dec[i] + 8, f"{fixed[i]+dec[i]:.0f} ms",
                 ha="center", fontsize=9.5, color="#44403c")
    ax0.set_xticks(x)
    ax0.set_xticklabels([f"H={H}" for H in show])
    ax0.set_ylabel("单次推理延迟 (ms)", fontsize=11)
    ax0.set_title("延迟账单：chunk 越大，解码越成主项", fontsize=13, fontweight="bold")
    ax0.legend(fontsize=9.5, loc="upper left")
    ax0.grid(axis="y", alpha=0.3)
    ax0.set_ylim(0, max(fixed + dec) * 1.18)

    duties = np.array([duty_pct(H) for H in HS])
    ax1.plot(HS, duties, "-o", color=BLUE, linewidth=2, markersize=6, label="每秒算力占用")
    ax1.axhline(100.0, color=RED, linestyle="--", linewidth=1.8, label="算力天花板 100%")
    ax1.axvspan(lo - 0.5, max(HS) + 1, color=GREEN, alpha=0.08)
    ax1.annotate(f"算力可行 H$\\geq${lo}", (lo, duty_pct(lo)),
                 textcoords="offset points", xytext=(10, 18), fontsize=10, color=GREEN,
                 fontweight="bold")
    ax1.set_xlabel("action chunk 长度 $H$（步）", fontsize=11)
    ax1.set_ylabel("每秒推理时间占比 (%)", fontsize=11)
    ax1.set_title("小 chunk 每次都要付固定开销", fontsize=13, fontweight="bold")
    ax1.set_ylim(0, max(duties) * 1.08)
    ax1.legend(fontsize=9.5)
    ax1.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig23-01-latency-bill-and-duty.png", dpi=150)
    plt.close(fig)

    # 图 2：陈旧时间/误差 + 成功率
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    errs = np.array([err_mm(H) for H in HS])
    ax0.plot(HS, errs, "-o", color=ORANGE, linewidth=2, markersize=6, label="陈旧造成的位置误差")
    ax0.axhline(TOL_MM, color=RED, linestyle="--", linewidth=1.8, label=f"抓取容差 ±{TOL_MM:.0f} mm")
    ax0.fill_between(HS, 0, TOL_MM, color=GREEN, alpha=0.08)
    ax0.set_xlabel("action chunk 长度 $H$（步）", fontsize=11)
    ax0.set_ylabel("位置误差 (mm)", fontsize=11)
    ax0.set_title("动作越「陈」，目标越走越远", fontsize=13, fontweight="bold")
    ax0.legend(fontsize=9.5)
    ax0.grid(alpha=0.3)

    suc = np.array([success(H) for H in HS])
    ax1.plot(HS, suc, "-o", color=GREEN, linewidth=2, markersize=6, label="抓取成功率")
    ax1.axhline(0.5, color=GREY, linestyle=":", linewidth=1.5, label="0.5 参考线")
    ax1.axvspan(lo - 0.5, hi + 0.5, color=BLUE, alpha=0.10, label=f"可行窗口 {lo}–{hi}")
    for H in HS:
        if H in (lo, hi):
            ax1.annotate(f"H={H}", (H, success(H)), textcoords="offset points",
                         xytext=(6, 10), fontsize=9.5, color="#44403c")
    ax1.set_xlabel("action chunk 长度 $H$（步）", fontsize=11)
    ax1.set_ylabel("抓取成功率", fontsize=11)
    ax1.set_title("算力下界与精度上界夹出可行窗口", fontsize=13, fontweight="bold")
    ax1.set_ylim(0, 1.05)
    ax1.legend(fontsize=9.5, loc="upper right")
    ax1.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig23-02-staleness-and-success.png", dpi=150)
    plt.close(fig)
    print(f"\n2 张图已写入 {FIG_DIR}")


if __name__ == "__main__":
    exp1_bill()
    lo = exp2_duty()
    hi = exp3_staleness()
    exp4_window(lo, hi)
    if "--plot" in sys.argv:
        make_plots(lo, hi)
