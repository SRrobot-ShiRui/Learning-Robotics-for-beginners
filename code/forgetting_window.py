#!/usr/bin/env python3
"""第 21 篇配套：机器人为什么必须「边走边忘」。

一个可跑的计时实验：每来一个新位姿，若把「从出发到现在的所有状态」都
留在窗口里重新做一次批优化，求解规模随步数线性增长、耗时按立方涨；
若固定滑窗大小 W，每步成本恒定。再比较两者的末端精度，看「忘」的代价。

三个实验：
  1) 全量历史 vs 固定滑窗：每步求解耗时（实测，微秒/毫秒级）
  2) 累计耗时：走 N 步，全量方案总耗时如何被滑窗方案甩开
  3) 精度：窗口太小会丢掉早期信息，末端误差如何随 W 变化（反直觉：
     不是记得越多越准，也不是越短越好，中间有个平台）

python3 forgetting_window.py          打印全部数字
python3 forgetting_window.py --plot   出 2 张图到 ../figs/
"""
import argparse
import time
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "figs"

SIGMA_ODO = 0.05
SIGMA_PRIOR = 1e-3
RNG = np.random.default_rng(20261130)


def make_trajectory(n=400):
    d = np.ones(n)
    u = d + RNG.normal(0, SIGMA_ODO, n)
    x_true = np.concatenate([[0.0], np.cumsum(d)])
    return u, x_true


def solve_chain(u, m, prior_pose=None, prior_info=None):
    """解一段长度 m 的链式最小二乘；可选携带一个标量先验（边缘化后的信息）。"""
    nv = m + 1
    H = np.zeros((nv, nv))
    b = np.zeros(nv)
    # 先验（窗口起点锚定）
    H[0, 0] += 1.0 / SIGMA_PRIOR ** 2
    b[0] += (prior_pose or 0.0) / SIGMA_PRIOR ** 2
    if prior_info:
        H[0, 0] += prior_info
    w = 1.0 / SIGMA_ODO ** 2
    for i in range(m):
        H[i, i] += w
        H[i + 1, i + 1] += w
        H[i, i + 1] -= w
        H[i + 1, i] -= w
        b[i + 1] += w * u[i]
        b[i] -= w * u[i]
    return np.linalg.solve(H, b)


def exp1_step_time(u, n=400):
    """每步求解耗时：全量历史（窗口随步数增长）vs 固定滑窗 W=30。"""
    print("=== 实验 1：每来一个新位姿，重算一次的耗时 ===")
    print(f"  {'已走步数':>10}{'全量历史 矩阵规模':>18}{'全量耗时(ms)':>15}{'滑窗 W=30 耗时(ms)':>20}")
    W = 30
    full_t, win_t = [], []
    checkpoints = [25, 50, 100, 200, 300, 400]
    for t in range(1, n + 1):
        # 全量：窗口 = 已走全部步数
        s = time.perf_counter()
        solve_chain(u[:t], t)
        dt_full = (time.perf_counter() - s) * 1000
        # 滑窗：窗口固定 W
        s = time.perf_counter()
        solve_chain(u[max(0, t - W):t], min(W, t))
        dt_win = (time.perf_counter() - s) * 1000
        full_t.append(dt_full); win_t.append(dt_win)
        if t in checkpoints:
            print(f"  {t:>10}{f'{t+1}x{t+1}':>18}{dt_full:>15.3f}{dt_win:>20.3f}")
    print(f"  末步全量/滑窗耗时比 ≈ {full_t[-1]/max(win_t[-1],1e-9):.1f} 倍")
    return np.array(full_t), np.array(win_t), checkpoints


def exp2_cumulative(full_t, win_t):
    print("\n=== 实验 2：走完 400 步的累计求解耗时 ===")
    cf, cw = float(np.sum(full_t)), float(np.sum(win_t))
    print(f"  全量历史累计 = {cf:.1f} ms；固定滑窗累计 = {cw:.1f} ms")
    print(f"  滑窗把总计算量压到 {cw/cf*100:.2f}%（省 {100-cw/cf*100:.2f}%）")
    print("  注意：全量方案的耗时按步数立方累计（每步解一次规模递增的稠密方程），")
    print("        步数再翻一倍，账会变得更难看——这就是「记太多会算不动」。")
    return cf, cw


def build_global(u, x_true, n, sigma_lm=0.15, every=40):
    """组装全局正规方程 H x = b（n+1 个变量），含三类因子：
    先验 x_0=0、里程计、周期性路标绝对位置观测。"""
    nv = n + 1
    H = np.zeros((nv, nv)); b = np.zeros(nv)
    H[0, 0] += 1.0 / SIGMA_PRIOR ** 2
    w = 1.0 / SIGMA_ODO ** 2
    for i in range(n):
        H[i, i] += w; H[i + 1, i + 1] += w
        H[i, i + 1] -= w; H[i + 1, i] -= w
        b[i + 1] += w * u[i]; b[i] -= w * u[i]
    wl = 1.0 / sigma_lm ** 2
    lm_nodes = list(range(every, n + 1, every))
    lm_read = {k: x_true[k] + RNG.normal(0, sigma_lm) for k in lm_nodes}
    for k, z in lm_read.items():
        H[k, k] += wl; b[k] += wl * z
    return H, b, lm_read


def exp3_accuracy(u, x_true, n=400):
    """三种「忘法」在同一全局模型下的对照（物理干净、无滚动注入）：

    A 全量  ：解全部 n+1 个变量（记得全）——精度基准，算力最贵
    B 硬截断：只解最后 W 个变量，被丢掉的历史用「开环积分值」当锚
              （天真地忘）——算力省，但丢掉了老观测里的信息
    C 边缘化：用 Schur 补把被丢掉的变量消元，信息压成一个先验
              （聪明地忘）——算力省，解与全量逐点一致（呼应第 19 篇）
    """
    print("\n=== 实验 3：三种「忘法」的精度对照（带路标观测） ===")
    L = x_true[-1]
    H, b, lm_read = build_global(u, x_true, n)
    x_full = np.linalg.solve(H, b)
    e_full = x_full[-1] - L
    x_open = np.concatenate([[0.0], np.cumsum(u)])       # 纯开环，用于硬截断的锚
    open_err = x_open[-1] - L

    print(f"  全量（记得全，含 {len(lm_read)} 个路标观测）末端误差 = {e_full:+.4f} m（精度基准）")
    print(f"  纯开环（完全不记、不看路标）末端误差 = {open_err:+.4f} m（对照）")
    def hard_truncate(W, sigma_lm=0.15):
        """工程师「天真地忘」：丢掉窗口之前的一切，只对最后 W 步重新建一个
        独立最小二乘，窗口起点锚到开环积分估计。老历史里的路标观测全部作废。"""
        m = n - W
        nv = W + 1
        Hw = np.zeros((nv, nv)); bw = np.zeros(nv)
        wa = 1.0 / (0.05 ** 2)
        Hw[0, 0] += wa
        bw[0] += wa * x_open[m]           # 用开环值当锚（带累积误差）
        w = 1.0 / SIGMA_ODO ** 2
        for i in range(W):
            Hw[i, i] += w; Hw[i + 1, i + 1] += w
            Hw[i, i + 1] -= w; Hw[i + 1, i] -= w
            bw[i + 1] += w * u[m + i]; bw[i] -= w * u[m + i]
        wl = 1.0 / sigma_lm ** 2
        for k, z in lm_read.items():       # 只保留窗口内的路标观测
            if m <= k <= n:
                idx = k - m
                Hw[idx, idx] += wl; bw[idx] += wl * z
        xw = np.linalg.solve(Hw, bw)
        return xw[-1]

    print(f"\n  {'窗口 W':>8}{'硬截断误差(m)':>16}{'边缘化误差(m)':>16}{'边缘化 vs 全量差(m)':>22}")
    rows = []
    for W in [10, 20, 30, 50, 80, 100, 200, 300]:
        m = n - W                     # 要丢掉的老状态个数
        Haa = H[:m, :m]; Hab = H[:m, m:]; Hba = H[m:, :m]; Hbb = H[m:, m:]
        ba = b[:m]; bb = b[m:]
        Hi = np.linalg.inv(Haa)
        # C 边缘化：Schur 补，被丢历史压成先验
        H_s = Hbb - Hba @ Hi @ Hab
        b_s = bb - Hba @ Hi @ ba
        x_B = np.linalg.solve(H_s, b_s)
        e_marg = x_B[-1] - L
        marg_diff = np.max(np.abs(x_B - x_full[m:]))
        # B 硬截断：独立重建窗口内最小二乘，老观测作废
        e_hard = hard_truncate(W) - L
        rows.append((W, e_hard, e_marg, marg_diff))
        print(f"  {W:>8}{e_hard:>16.4f}{e_marg:>16.4f}{marg_diff:>22.2e}")
    print("\n  结论：边缘化方案在任意窗口下末端误差都与全量一致（差在 1e-12 量级），")
    print("        硬截断则把老路标观测一并作废、只能靠开环值当锚，误差明显偏大；")
    print("        窗口开到很大、把多数路标重新纳进来才勉强追上。二者算力都是 O(W³)。")
    print("        所以『边走边忘』不是记性差，也不是少算一点就行——")
    print("        必须把被忘掉的历史压成先验，才能既省算力又不丢精度。")
    return rows, e_full, open_err


def make_plots(full_t, win_t, checkpoints, acc_rows, e_full, open_err):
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
    steps = np.arange(1, len(full_t) + 1)

    # ---- fig21-01：每步耗时 + 累计耗时 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 5.2))
    # 平滑单点抖动：用反射填充避免边界补零造成的尾部假性下降
    def smooth(y, k=9):
        pad = k // 2
        yp = np.pad(y, (pad, pad), mode="edge")
        return np.convolve(yp, np.ones(k) / k, mode="valid")
    ax1.plot(steps, smooth(full_t), color="#dc2626", lw=2, label="全量历史（窗口随步数增长）")
    ax1.plot(steps, smooth(win_t), color="#16a34a", lw=2, label="固定滑窗 $W=30$")
    ax1.set_xlabel("已走步数")
    ax1.set_ylabel("单次求解耗时 / ms（9 点滑动平均）")
    ax1.set_title("记得越多，每一步都要重算更大的矩阵")
    ax1.legend(fontsize=10)
    ax1.grid(alpha=0.3)

    cum_f = np.cumsum(full_t); cum_w = np.cumsum(win_t)
    ax2.plot(steps, cum_f, color="#dc2626", lw=2.2, label="全量历史累计")
    ax2.plot(steps, cum_w, color="#16a34a", lw=2.2, label="固定滑窗累计")
    ax2.fill_between(steps, cum_w, cum_f, color="#fca5a5", alpha=0.25)
    ax2.set_xlabel("已走步数")
    ax2.set_ylabel("累计求解耗时 / ms")
    ax2.set_title("走完 400 步，两种记忆策略的算力账单")
    ax2.legend(fontsize=10)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig21-01-memory-vs-compute.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    # ---- fig21-02：窗口大小 vs 末端误差 ----
    fig, ax = plt.subplots(figsize=(8, 5.0))
    Ws = [r[0] for r in acc_rows]
    hard = [abs(r[1]) for r in acc_rows]
    marg = [abs(r[2]) for r in acc_rows]
    ax.plot(Ws, hard, "o-", color="#dc2626", lw=2, ms=8, label="硬截断：天真地扔掉老历史")
    ax.plot(Ws, marg, "s-", color="#16a34a", lw=2, ms=8, label="边缘化：压成先验再忘")
    ax.axhline(abs(e_full), color="#16a34a", ls="--", lw=1.4,
               label=f"全量基准 = {abs(e_full):.4f} m")
    ax.axhline(abs(open_err), color="#dc2626", ls=":", lw=1.4,
               label=f"纯开环 = {abs(open_err):.4f} m")
    ax.set_xscale("log")
    ax.set_xlabel("滑窗大小 $W$（保留多少个历史位姿，log 刻度）")
    ax.set_ylabel("末端位置误差绝对值 / m")
    ax.set_title("同样省算力，怎么「忘」决定精度保不保得住")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(OUT / "fig21-02-window-vs-accuracy.png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    print(f"\n[plot] 2 张图已写入 {OUT}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()
    n = 400
    u, x_true = make_trajectory(n)
    full_t, win_t, cps = exp1_step_time(u, n)
    exp2_cumulative(full_t, win_t)
    acc_rows, e_full, open_err = exp3_accuracy(u, x_true, n)
    print("\n说明：耗时为本机 numpy 稠密求解的实测值，绝对数随机器变化，")
    print("      但『全量随规模立方增长 / 滑窗恒定』的形状不随机器改变。")
    if args.plot:
        make_plots(full_t, win_t, cps, acc_rows, e_full, open_err)
    print("全部数字由本脚本实跑生成，可直接复现。")


if __name__ == "__main__":
    main()
