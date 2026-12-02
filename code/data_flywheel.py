#!/usr/bin/env python3
"""第 20 篇配套：数据飞轮的边际收益，一个可复算的参数化模型。

用学习曲线（幂律误差）把「再采 10 倍数据」翻译成钱和百分点：
  E(D) = E_inf + a * D^(-alpha)        误差随数据量下降，但有不可约下限 E_inf
  有效样本：重复率 rho 下，D_eff = D * (1-rho) 的边际仍递减
  成本：采集 + 标注 + 训练算力，C(D) 近似线性 + 固定开销

展示四件事：
  1) 幂律学习曲线：从 1 万到 100 万条，误差下降越来越慢
  2) 边际收益：每翻 10 倍改善多少，且这个数字一路缩小
  3) 重复数据：冗余采集让「有效新样本」远少于名义条数
  4) 收益/成本拐点：越过某个规模后，再多数据的性价比塌掉

所有参数均为量级假设，用于说明口径与结论形状，不对应任何真实项目。
python3 data_flywheel.py          打印全部数字
python3 data_flywheel.py --plot   出 2 张图到 ../figs/
"""
import argparse
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "figs"

# ---- 参数化量级假设 ----
E_INF = 0.08          # 不可约误差下限（8%）
A = 0.62              # 学习曲线系数
ALPHA = 0.32          # 幂律指数（越小，收益递减越快）
D0 = 10_000           # 起始规模（条）
COST_PER_1K = 1.0     # 每 1000 条数据的采集+标注+训练综合成本（万元）
FIXED = 3.0           # 固定开销（万元）：环境、基线、评测协议


def err(D):
    """学习曲线误差（成功率 = 1 - E）。"""
    D = np.asarray(D, dtype=float)
    return E_INF + A * (D / D0) ** (-ALPHA)


def cost(D):
    """总成本（万元）：固定开销 + 线性采集成本。"""
    D = np.asarray(D, dtype=float)
    return FIXED + COST_PER_1K * D / 1000.0


def exp1_curve():
    print("=== 实验 1：幂律学习曲线（误差 E(D) = E_inf + a*(D/D0)^-alpha）===")
    scales = [1, 2, 5, 10, 20, 50, 100]
    print(f"  {'数据规模':>14}{'误差 E':>12}{'成功率':>12}{'总成本/万元':>14}")
    for k in scales:
        D = D0 * k
        print(f"  {D:>14,}{err(D):>12.4f}{1-err(D):>12.4f}{cost(D):>14.1f}")
    print(f"  参数：E_inf={E_INF}, a={A}, alpha={ALPHA}, D0={D0:,}")
    return scales


def exp2_marginal():
    print("\n=== 实验 2：每翻 10 倍数据的边际改善（这才是『再采 10 倍』的真实含义）===")
    print(f"  {'区间':>22}{'误差下降(百分点)':>18}{'成本增量(万元)':>18}{'每万元买到的百分点':>20}")
    for lo, hi in [(10_000, 100_000), (100_000, 1_000_000), (1_000_000, 10_000_000)]:
        de = (err(lo) - err(hi)) * 100
        dc = cost(hi) - cost(lo)
        print(f"  {lo:>10,}→{hi:<10,}{de:>18.2f}{dc:>18.1f}{de/dc:>20.4f}")
    print("  结论：同样『翻 10 倍』，第二个区间的成本是第一个的 10 倍，")
    print("        买到的误差下降却不到 1/2，单位收益缩到约 1/20。")


def exp3_duplication():
    print("\n=== 实验 3：重复数据让『有效新样本』远少于名义条数 ===")
    print(f"  {'名义采集(条)':>14}{'重复率 rho':>12}{'有效新样本':>14}{'实际误差':>12}{'与无重复差':>14}")
    D_nom = 1_000_000
    base = err(D_nom)
    for rho in [0.0, 0.3, 0.5, 0.7, 0.9]:
        D_eff = D_nom * (1 - rho)
        e = err(D_eff)
        print(f"  {D_nom:>14,}{rho:>12.1f}{int(D_eff):>14,}{e:>12.4f}{(e-base)*100:>13.2f}pp")
    print("  结论：名义『100 万条』若 70% 是近似重复，实际只相当于 30 万条独立样本；")
    print("        采集量翻上去、误差却不掉，根因往往是多样性而非数量。")


def exp4_knee(scales):
    print("\n=== 实验 4：收益/成本拐点 ===")
    print(f"  {'规模(万条)':>12}{'误差':>10}{'总成本':>10}{'单位成本收益(pp/万元)':>24}")
    prev_e, prev_c = err(D0), cost(D0)
    rows = []
    for k in scales:
        D = D0 * k
        e, c = err(D), cost(D)
        de = (prev_e - e) * 100        # 相对上一档新增的误差下降
        dc = c - prev_c                # 相对上一档新增的成本
        # 起始档没有「上一档增量」可比，记为 None（不参与单调性判断）
        ratio = (de / dc) if (dc > 0 and k > 1) else None
        rows.append((k, e, c, ratio))
        shown = f"{ratio:.4f}" if ratio is not None else "—（起始档）"
        print(f"  {D/10000:>12.1f}{e:>10.4f}{c:>10.1f}{shown:>24}")
        prev_e, prev_c = e, c
    vals = [r[3] for r in rows if r[3] is not None]
    mono = all(vals[i] > vals[i + 1] for i in range(len(vals) - 1))
    print(f"  从第一档可比增量（2 万条，{vals[0]:.4f}）到 100 万条（{vals[-1]:.4f}），"
          f"单调下降 = {mono}；缩到 {vals[0]/vals[-1]:.0f} 分之一。")
    print("  这就是『再采 10 倍数据有时只是浪费』的量化含义——不是数据没用，是边际收益塌了。")
    return rows


def make_plots(scales, knee_rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    cands = ["Noto Sans CJK SC", "Noto Sans CJK JP", "Noto Serif CJK SC",
             "WenQuanYi Zen Hei", "Noto Sans CJK KR"]
    avail = {f.name for f in font_manager.fontManager.ttflist}
    for c in cands:
        if c in avail:
            plt.rcParams["font.sans-serif"] = [c]
            break
    plt.rcParams["axes.unicode_minus"] = False
    OUT.mkdir(parents=True, exist_ok=True)

    Ds = np.logspace(4, 7, 200)
    # ---- fig20-01：学习曲线 + 每 10 倍边际改善 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    ax1.semilogx(Ds, err(Ds) * 100, color="#2563eb", lw=2.4)
    ax1.axhline(E_INF * 100, color="#dc2626", ls="--", lw=1.6,
                label=f"不可约下限 $E_\\infty$={E_INF*100:.0f}%")
    for k in [1, 10, 100]:
        D = D0 * k
        ax1.plot(D, err(D) * 100, "o", color="#ea580c", ms=8)
        off = (8, -34) if k == 1 else (6, 10)
        ax1.annotate(f"{D/10000:.0f}万条\n{err(D)*100:.1f}%", (D, err(D) * 100),
                     textcoords="offset points", xytext=off, fontsize=9, color="#9a3412")
    ax1.set_xlabel("数据量 $D$（条，log 刻度）")
    ax1.set_ylabel("误差 $E(D)$ / %")
    ax1.set_title("幂律学习曲线：越往后，曲线越平")
    ax1.set_ylim(0, 82)
    ax1.legend(fontsize=10, loc="lower left")
    ax1.grid(alpha=0.3, which="both")

    intervals = ["1万→10万", "10万→100万", "100万→1000万"]
    gains, costs = [], []
    for lo, hi in [(10_000, 100_000), (100_000, 1_000_000), (1_000_000, 10_000_000)]:
        gains.append((err(lo) - err(hi)) * 100)
        costs.append(cost(hi) - cost(lo))
    x = np.arange(3)
    bars = ax2.bar(x, gains, color="#16a34a", width=0.5, label="误差下降 / 百分点")
    for b, g in zip(bars, gains):
        ax2.text(b.get_x() + b.get_width() / 2, g + 0.15, f"{g:.2f}pp",
                 ha="center", fontsize=9, color="#14532d")
    ax2.set_xticks(x)
    ax2.set_xticklabels(intervals, fontsize=9)
    ax2.set_ylabel("误差下降 / 百分点")
    ax2.set_title("每翻 10 倍，买到的改善越来越少")
    ax2b = ax2.twinx()
    ax2b.plot(x, costs, "o-", color="#dc2626", lw=2, ms=8, zorder=5,
              label="成本增量 / 万元")
    ax2b.set_ylabel("成本增量 / 万元", color="#dc2626")
    ax2b.tick_params(axis="y", labelcolor="#dc2626")
    import matplotlib.patheffects as pe
    white_edge = [pe.withStroke(linewidth=2.5, foreground="white")]
    for xi, c in zip(x, costs):
        ax2b.annotate(f"{c:.0f}万元", (xi, c), textcoords="offset points",
                      xytext=(0, -14) if xi == 2 else (10, -12),
                      ha="center" if xi == 2 else "left",
                      fontsize=9, color="#b91c1c", weight="bold",
                      path_effects=white_edge)
    ax2.set_ylim(0, max(gains) * 1.35)
    ax2.grid(alpha=0.3, axis="y")
    fig.tight_layout()
    fig.savefig(OUT / "fig20-01-learning-curve-and-marginal.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    # ---- fig20-02：重复率影响 + 单位成本收益拐点 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    D_nom = 1_000_000
    rhos = np.linspace(0, 0.9, 100)
    eff = D_nom * (1 - rhos)
    ax1.plot(rhos * 100, err(eff) * 100, color="#7c3aed", lw=2.4)
    ax1.axhline(err(D_nom) * 100, color="#94a3b8", ls="--", lw=1.3, label="名义 100 万条（无重复）")
    for r, off, ha in [(0.3, (0, -26), "center"), (0.5, (0, -26), "center"),
                       (0.7, (-6, 14), "right")]:
        ax1.plot(r * 100, err(D_nom * (1 - r)) * 100, "o", color="#ea580c", ms=7)
        ax1.annotate(f"rho={r:.1f}: {err(D_nom*(1-r))*100:.1f}%",
                     (r * 100, err(D_nom * (1 - r)) * 100),
                     textcoords="offset points", xytext=off, ha=ha,
                     fontsize=8.5, color="#9a3412")
    ax1.set_xlabel("重复率 $\\rho$ / %")
    ax1.set_ylabel("实际误差 $E(D_{eff})$ / %")
    ax1.set_title("名义 100 万条，重复越多越接近『白采』")
    ax1.legend(fontsize=9)
    ax1.grid(alpha=0.3)

    ks = [r[0] for r in knee_rows if r[3] is not None]
    ratios = [r[3] for r in knee_rows if r[3] is not None]
    ax2.plot([D0 * k / 10000 for k in ks], ratios, "o-", color="#0891b2", lw=2, ms=8)
    for k, v in zip(ks, ratios):
        ax2.annotate(f"{v:.3f}", (D0 * k / 10000, v), textcoords="offset points",
                     xytext=(0, 9), ha="center", fontsize=8, color="#155e75")
    ax2.set_xscale("log")
    ax2.set_xlabel("新增到的规模 / 万条（log 刻度）")
    ax2.set_ylabel("单位成本收益 / (百分点/万元)")
    ax2.set_title("收益/成本拐点：越过某一档后单调下滑")
    ax2.grid(alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(OUT / "fig20-02-duplication-and-knee.png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    print(f"\n[plot] 2 张图已写入 {OUT}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()
    scales = exp1_curve()
    exp2_marginal()
    exp3_duplication()
    knee_rows = exp4_knee(scales)
    print("\n说明：参数均为量级假设，用于演示核算口径与结论形状，不对应任何真实项目。")
    if args.plot:
        make_plots(scales, knee_rows)
    print("全部数字由本脚本实跑生成，可直接复现。")


if __name__ == "__main__":
    main()
