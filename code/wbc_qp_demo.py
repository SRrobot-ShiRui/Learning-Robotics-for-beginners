#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
第 22 篇配套代码：全身控制里「一堆任务 + 一堆硬约束」怎么变成一个可解的方程。

只依赖 numpy / matplotlib。全部数字来自本脚本实跑。

三组可复算的实验：
  1. 过约束任务集（6 维末端跟踪 + 4 维姿态/质心保持，只有 8 个关节速度），
     权重如何改变两者残差，得到一条可核对的权衡曲线。
  2. 关节速度限幅作为硬约束（投影到边界）与只写在目标里的惩罚项，
     在超出执行器能力时分别给出什么结果、违反量是多少。
  3. 稠密正规方程每步求解耗时随变量数 n 的增长，与 1 kHz 控制环的 1 ms 预算对照。

运行：
  python3 wbc_qp_demo.py           # 打印全部实验数字
  python3 wbc_qp_demo.py --plot    # 另存 3 张图到同级 ../figs/
"""
import sys
import time
from pathlib import Path

import numpy as np

RNG = np.random.default_rng(20261207)
FIG_DIR = Path(__file__).resolve().parent.parent / "figs"


# ---------------------------------------------------------------------------
# 带上下界的二次型求解：min 0.5 x^T H x - b^T x, s.t. lo <= x <= hi
# 用原始主动集：越界的变量固定到边界，剩下自由变量重新解线性方程，有限步收敛。
# lo / hi 是与 x 同长的数组，便于逐关节给不同限幅。
# ---------------------------------------------------------------------------
def solve_box_qp(H, b, lo, hi):
    n = len(b)
    x = np.zeros(n)                      # 待求的关节速度
    fixed = np.zeros(n, dtype=bool)      # 已被压到边界的变量
    for _ in range(n + 2):
        idx = np.where(~fixed)[0]        # 当前仍自由的变量下标
        # 已固定变量当作常数挪到右端：H_ff x_f = b_f - H_fc x_c
        rhs = b[idx] - H[np.ix_(idx, fixed)] @ x[fixed]
        x[idx] = np.linalg.solve(H[np.ix_(idx, idx)], rhs)
        # 找出仍越界的自由变量，取越界最严重的一个固定到边界
        bad = np.where((~fixed) & ((x > hi + 1e-12) | (x < lo - 1e-12)))[0]
        if len(bad) == 0:
            break
        k = bad[np.argmax(np.maximum(x[bad] - hi[bad], lo[bad] - x[bad]))]
        x[k] = np.clip(x[k], lo[k], hi[k])
        fixed[k] = True
    return x, int(fixed.sum())


def make_tasks(n=8):
    """过约束任务集：10 个标量约束，却只有 n=8 个关节速度可调。"""
    J_e = RNG.normal(0, 0.35, (6, n))       # 末端线速度 3 + 角速度 3
    J_p = RNG.normal(0, 0.30, (4, n))       # 躯干姿态 3 + 质心高度 1
    v_des = np.array([0.30, 0.10, -0.20, 0.0, 0.0, 0.0])
    return J_e, J_p, v_des


def build_normal_eq(J_e, J_p, v_des, w1, w2=1.0, lam=1e-4):
    """把加权最小二乘写成 H x = b（正规方程）。"""
    n = J_e.shape[1]
    H = w1 * (J_e.T @ J_e) + w2 * (J_p.T @ J_p) + lam * np.eye(n)
    b = w1 * (J_e.T @ v_des)
    return H, b


def exp1_weight_tradeoff():
    print("=" * 72)
    print("实验 1  过约束任务集：权重如何改变两个残差")
    print("=" * 72)
    J_e, J_p, v_des = make_tasks()
    n = J_e.shape[1]
    lo = np.full(n, -0.8)                # 关节速度限幅 rad/s
    hi = np.full(n, 0.8)
    rows = []
    for w1 in [0.01, 0.03, 0.1, 0.3, 1.0, 3.0, 10.0, 30.0, 100.0, 1000.0]:
        H, b = build_normal_eq(J_e, J_p, v_des, w1)
        x, nact = solve_box_qp(H, b, lo, hi)
        e_e = np.linalg.norm(J_e @ x - v_des)   # 末端跟踪残差
        e_p = np.linalg.norm(J_p @ x)           # 姿态/质心保持残差
        rows.append((w1, e_e, e_p, np.abs(x).max(), nact))
        print(f"  w1={w1:8.2f}  末端残差={e_e:.4f}  姿态残差={e_p:.4f}  "
              f"max|x|={np.abs(x).max():.4f}  触界变量={nact}")
    print(f"  末端残差从 {rows[0][1]:.4f} 降到 {rows[-1][1]:.4f}，"
          f"姿态残差从 {rows[0][2]:.4f} 升到 {rows[-1][2]:.4f}")
    return np.array(rows)


def exp2_hard_vs_penalty():
    print()
    print("=" * 72)
    print("实验 2  超出执行器能力时：限幅写成硬约束 vs 只写成惩罚项")
    print("=" * 72)
    J_e, J_p, _ = make_tasks()
    n = J_e.shape[1]
    v_big = np.array([1.50, 0.50, -1.00, 0.30, 0.20, -0.10])
    lo = np.full(n, -0.8)
    hi = np.full(n, 0.8)
    H, b = build_normal_eq(J_e, J_p, v_big, w1=10.0)

    x_hard, nact = solve_box_qp(H, b, lo, hi)
    x_soft = np.linalg.solve(H, b)             # 不投影，只靠正则项压幅度
    e_hard = np.linalg.norm(J_e @ x_hard - v_big)
    e_soft = np.linalg.norm(J_e @ x_soft - v_big)
    viol_hard = np.maximum(np.abs(x_hard) - hi, 0).max()
    viol_soft = np.maximum(np.abs(x_soft) - hi, 0).max()
    n_over = int((np.abs(x_soft) > hi + 1e-9).sum())

    print(f"  硬约束：max|x|={np.abs(x_hard).max():.4f}  最大违反量={viol_hard:.6f}  "
          f"末端残差={e_hard:.4f}  触界变量={nact}")
    print(f"  仅惩罚：max|x|={np.abs(x_soft).max():.4f}  最大违反量={viol_soft:.4f}  "
          f"末端残差={e_soft:.4f}  超限变量={n_over}/{n}")
    print(f"  惩罚项把末端残差压低 {(e_hard-e_soft)/e_hard*100:.1f}%，"
          f"代价是 {n_over} 个关节速度超限（最大超 {viol_soft:.3f} rad/s）")
    return x_hard, x_soft, lo, hi, (e_hard, e_soft, viol_hard, viol_soft, n_over)


def exp3_compute_budget():
    print()
    print("=" * 72)
    print("实验 3  稠密正规方程每步耗时 vs 1 kHz 控制环 1 ms 预算")
    print("=" * 72)
    ns = [6, 12, 24, 36, 48, 64, 96, 128, 192, 256, 384, 512, 768, 1024]
    rows = []
    for n in ns:
        M = RNG.normal(0, 1, (n, n))
        H = M @ M.T / n + np.eye(n)            # 对称正定
        b = RNG.normal(0, 1, n)
        np.linalg.solve(H, b)                   # 预热，避开首次 BLAS 初始化
        rep = max(10, 20000 // n)               # 大矩阵少跑几轮，控制总时长
        t0 = time.perf_counter()
        for _ in range(rep):
            np.linalg.solve(H, b)
        dt = (time.perf_counter() - t0) / rep * 1000.0   # ms
        rows.append((n, dt))
        print(f"  n={n:5d}  每步 {dt:8.4f} ms  "
              f"{'超预算' if dt > 1.0 else '预算内'}")
    d = np.array(rows)
    # 小矩阵被 BLAS 固定开销主导，只用 n>=128 这一段拟合增长指数
    big = d[d[:, 0] >= 128]
    p = np.polyfit(np.log(big[:, 0]), np.log(big[:, 1]), 1)[0]
    over = [r for r in rows if r[1] > 1.0]
    print(f"  n>=128 段对数拟合增长指数 = {p:.2f}（稠密分解理论约 3）")
    if over:
        print(f"  首次超过 1 ms 预算：n={int(over[0][0])}，耗时 {over[0][1]:.4f} ms")
    print("  注：计时为某次运行示例值，绝对数随机器与 BLAS 线程数波动。")
    return d


def make_plots(r1, hard, soft, lo, hi, r3):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    cjk = [f.name for f in font_manager.fontManager.ttflist if "Noto Sans CJK" in f.name]
    plt.rcParams["font.sans-serif"] = cjk + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    ORANGE, BLUE, RED = "#ea580c", "#2563eb", "#dc2626"
    lim = hi[0]

    # 图 1：任务堆叠示意 + 权重权衡曲线
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    ax0.axis("off")
    ax0.set_title("过约束任务集：10 个约束、8 个关节速度", fontsize=13, fontweight="bold", pad=14)
    blocks = [
        (0.05, 0.72, 0.42, 0.16, "$w_1\\,\\|J_e x - v_{des}\\|^2$  (6 维)", "#ffedd5", "末端跟踪"),
        (0.53, 0.72, 0.42, 0.16, "$w_2\\,\\|J_p x\\|^2$  (4 维)", "#dbeafe", "姿态 / 质心保持"),
        (0.05, 0.44, 0.90, 0.16, "$H = w_1 J_e^T J_e + w_2 J_p^T J_p + \\lambda I$", "#fef3c7", "正规方程"),
        (0.05, 0.16, 0.90, 0.16, "$lo\\ \\leq\\ x\\ \\leq\\ hi$（关节速度限幅，硬约束）", "#fee2e2", "约束"),
    ]
    for x, y, w, h, txt, color, label in blocks:
        ax0.add_patch(plt.Rectangle((x, y), w, h, transform=ax0.transAxes,
                                    facecolor=color, edgecolor="#78716c", linewidth=1.2))
        ax0.text(x + 0.012, y + h / 2 + 0.030, label, transform=ax0.transAxes,
                 fontsize=11, fontweight="bold", color="#44403c", va="center")
        ax0.text(x + w / 2, y + h / 2 - 0.030, txt, transform=ax0.transAxes,
                 fontsize=11.5, ha="center", va="center", color="#1c1917")
    ax0.text(0.5, 0.045, "约束数多于自由度 → 两个任务无法同时精确满足",
             transform=ax0.transAxes, fontsize=11, ha="center", color="#78716c")

    ax1.plot(r1[:, 1], r1[:, 2], "-o", color=BLUE, linewidth=2, markersize=6)
    # 只标 5 个代表点：曲线两端点间距很小，全标会互相压住
    for i in (0, 2, 4, 6, 9):
        w, ee, ep = r1[i, 0], r1[i, 1], r1[i, 2]
        dy = -16 if i in (0, 9) else 8  # 两端点放下方，避免顶标题或互相压住
        ax1.annotate(f"$w_1$={w:g}", (ee, ep), textcoords="offset points",
                     xytext=(7, dy), fontsize=9, color="#57534e")
    ax1.set_ylim(-0.06, 0.56)
    ax1.set_xlabel("末端跟踪残差 $\|J_e x - v_{des}\|$", fontsize=11)
    ax1.set_ylabel("姿态 / 质心保持残差 $\|J_p x\|$", fontsize=11)
    ax1.set_title("权重扫描得到的可核对权衡曲线", fontsize=13, fontweight="bold")
    ax1.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig22-01-task-stacking-and-tradeoff.png", dpi=150)
    plt.close(fig)

    # 图 2：硬约束 vs 仅惩罚的关节速度分布
    fig, ax = plt.subplots(figsize=(10, 5.2))
    idx = np.arange(len(hard))
    ax.bar(idx - 0.2, hard, width=0.4, color=BLUE, label="限幅作为硬约束")
    ax.bar(idx + 0.2, soft, width=0.4, color=ORANGE, label="限幅只写成惩罚项")
    ax.axhline(lim, color=RED, linestyle="--", linewidth=1.6, label=f"限幅 $\\pm${lim} rad/s")
    ax.axhline(-lim, color=RED, linestyle="--", linewidth=1.6)
    over_idx = np.where(np.abs(soft) > hi + 1e-9)[0]
    for k in over_idx:
        ax.annotate("超限", (k + 0.2, soft[k]), textcoords="offset points",
                    xytext=(0, 6 if soft[k] > 0 else -16), ha="center",
                    fontsize=9, color=RED, fontweight="bold")
    ax.set_xticks(idx)
    ax.set_xticklabels([f"$x_{{{i+1}}}$" for i in idx], fontsize=9)
    ax.set_ylabel("关节速度 (rad/s)", fontsize=11)
    ax.set_title("同一个越界指令：硬约束把解压在边界，惩罚项会穿出去", fontsize=13, fontweight="bold")
    ax.set_ylim(-6.2, 5.0)              # 上下留白：图例与超限标注不压住柱子
    ax.legend(loc="upper right", fontsize=10)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig22-02-hard-limit-vs-penalty.png", dpi=150)
    plt.close(fig)

    # 图 3：算力账单
    fig, ax = plt.subplots(figsize=(9.5, 5.2))
    ax.plot(r3[:, 0], r3[:, 1], "-o", color=ORANGE, linewidth=2, markersize=6, label="实跑每步耗时")
    ax.axhline(1.0, color=RED, linestyle="--", linewidth=1.8, label="1 kHz 控制环预算 (1 ms)")
    ax.set_yscale("log")
    ax.set_xlabel("状态/关节变量数 $n$", fontsize=11)
    ax.set_ylabel("每步求解耗时 (ms, 对数轴)", fontsize=11)
    ax.set_title("稠密正规方程的算力账单：大 $n$ 段按立方增长", fontsize=13, fontweight="bold")
    for n, dt in r3:
        if n in (12, 128, 384, 1024):
            ax.annotate(f"{dt:.3f} ms", (n, dt), textcoords="offset points",
                        xytext=(6, 8), fontsize=9, color="#44403c")
    ax.legend(fontsize=10, loc="upper left")
    ax.grid(alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig22-03-compute-budget-vs-n.png", dpi=150)
    plt.close(fig)
    print(f"\n3 张图已写入 {FIG_DIR}")


if __name__ == "__main__":
    r1 = exp1_weight_tradeoff()
    xh, xs, lo, hi, stats = exp2_hard_vs_penalty()
    r3 = exp3_compute_budget()
    if "--plot" in sys.argv:
        make_plots(r1, xh, xs, lo, hi, r3)
