#!/usr/bin/env python3
"""第 19 篇配套：因子图与滑窗优化的最小可运行模型。

只用 numpy，把「状态估计」写成一个稀疏线性最小二乘：
  变量  x_0..x_N      机器人沿直线运动的一维位置
  先验因子  x_0 = 0
  里程计因子  x_{i+1} - x_i = u_i   （u_i 是带噪声的位移读数）
  回环因子  x_N - x_0 = L           （走到终点时认出了起点地标）

展示四件事：
  1) 因子图 = 一堆残差，组装成正规方程 H = J^T J，H 天然稀疏
  2) 无回环时，批优化解与开环积分逐点相同（因子图不是魔法）
  3) 加一条回环因子，整条轨迹被一次性拉回（全局一致性）
  4) Schur 补边缘化：消掉最老的 m 个状态，剩余解不变，被丢掉的
     信息变成一个先验项（滑窗的核心），并观察先验的 fill-in

python3 factor_graph_demo.py          打印全部数字
python3 factor_graph_demo.py --plot   同时出 3 张图到 ../figs/
"""
import argparse
import sys
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent.parent / "figs"

# ---- 固定工况 ----
N = 60                 # 60 段位移，61 个位姿节点
STEP = 1.0             # 真实每段位移 1 m
SIGMA_ODO = 0.05       # 里程计读数噪声 (m)
SIGMA_PRIOR = 1e-3     # 起点锚定（很硬）
SIGMA_LOOP = 0.02      # 回环观测噪声 (m)
RNG = np.random.default_rng(20261130)


def make_data():
    """真实轨迹 + 带噪声的里程计读数。"""
    d = np.full(N, STEP)                          # 真实位移
    x_true = np.concatenate([[0.0], np.cumsum(d)])   # 真值，长度 N+1
    u = d + RNG.normal(0, SIGMA_ODO, N)           # 里程计读数
    L = x_true[-1]                                # 真实总位移 60 m
    return x_true, u, L


def build_normal(u, L, loop=True, loop_reading=None):
    """组装加权正规方程 H x = b。J 已按 1/sigma 加权，故 H = J^T J, b = J^T y。"""
    nv = N + 1
    rows = []
    if loop and loop_reading is None:
        loop_reading = L
    # 先验因子
    j = np.zeros(nv); j[0] = 1.0 / SIGMA_PRIOR
    rows.append((j, 0.0 / SIGMA_PRIOR))
    # 里程计因子
    for i in range(N):
        j = np.zeros(nv)
        j[i + 1] = 1.0 / SIGMA_ODO
        j[i] = -1.0 / SIGMA_ODO
        rows.append((j, u[i] / SIGMA_ODO))
    # 回环因子
    if loop:
        j = np.zeros(nv)
        j[N] = 1.0 / SIGMA_LOOP
        j[0] = -1.0 / SIGMA_LOOP
        rows.append((j, loop_reading / SIGMA_LOOP))
    J = np.array([r[0] for r in rows])
    y = np.array([r[1] for r in rows])
    H = J.T @ J
    b = J.T @ y
    return H, b, J


def solve(H, b):
    return np.linalg.solve(H, b)


def exp1_sparsity(u, L):
    H, b, J = build_normal(u, L, loop=True)
    nz = np.count_nonzero(H)
    frac = nz / H.size
    # 三对角带内非零（|i-j|<=1）之外的元素，就是回环带来的角点耦合
    offband = 0
    for i in range(H.shape[0]):
        for j in range(H.shape[1]):
            if H[i, j] != 0 and abs(i - j) > 1:
                offband += 1
    x_hat = solve(H, b)
    x_odom = np.concatenate([[0.0], np.cumsum(u)])
    H_no, b_no, _ = build_normal(u, L, loop=False)
    x_noloop = solve(H_no, b_no)
    print("=== 实验 1：因子图 = 稀疏正规方程 ===")
    print(f"  变量数 {H.shape[0]}，因子数 {J.shape[0]}（1 先验 + {N} 里程计 + 1 回环）")
    print(f"  H 非零元 {nz} / {H.size}，稀疏度 {frac*100:.2f}%（带状之外仅 {offband} 个，来自回环）")
    print(f"  无回环批优化解 vs 开环积分：max|x_batch - x_odom| = "
          f"{np.max(np.abs(x_noloop - x_odom)):.3e} m  → 无新信息时两者逐点相同")
    print(f"  开环末端误差 = {x_odom[-1] - L:+.4f} m（真值 {L:.1f} m）")
    return H, b, x_hat, x_odom, x_noloop


def exp2_loop(u, L, x_true, x_hat, x_odom):
    print("\n=== 实验 2：一条回环因子拉回整条轨迹 ===")
    e_odo = x_odom - x_true
    e_bat = x_hat - x_true
    print(f"  开环末端误差      = {e_odo[-1]:+.4f} m, 全程 RMS = {np.sqrt(np.mean(e_odo**2)):.4f} m")
    print(f"  加回环后末端误差  = {e_bat[-1]:+.4f} m, 全程 RMS = {np.sqrt(np.mean(e_bat**2)):.4f} m")
    print(f"  全程 RMS 改善     = {(1 - np.sqrt(np.mean(e_bat**2))/np.sqrt(np.mean(e_odo**2)))*100:.1f}%")
    corr = x_hat - x_odom
    kmax = int(np.argmax(np.abs(corr)))
    print(f"  修正量 |x_batch-x_odom|：起点 {corr[0]:+.4f} m → 1/4 处 {corr[N//4]:+.4f} m "
          f"→ 1/2 处 {corr[N//2]:+.4f} m → 末端 {corr[-1]:+.4f} m")
    print(f"  最大修正 {np.max(np.abs(corr)):.4f} m 出现在节点 {kmax}（末端附近）；"
          f"中间节点同样被平滑调整，说明是整条轨迹一起被修正，而非只在终点补一刀")
    return e_odo, e_bat


def exp3_schur(H, b, x_hat):
    print("\n=== 实验 3：Schur 补边缘化（滑窗丢掉最老状态，信息不丢） ===")
    print(f"  {'消掉的状态数 m':>14}{'剩余解 vs 全量解 max diff':>28}{'先验项非零元':>16}{'先验密度':>12}")
    rows = []
    for m in [1, 5, 10, 20, 40]:
        Haa = H[:m, :m]; Hab = H[:m, m:]; Hba = H[m:, :m]; Hbb = H[m:, m:]
        ba = b[:m]; bb = b[m:]
        Hi = np.linalg.inv(Haa)
        Hprior = Hba @ Hi @ Hab           # 被消掉状态压成的先验信息
        H_schur = Hbb - Hprior
        b_schur = bb - Hba @ Hi @ ba
        x_B = solve(H_schur, b_schur)
        diff = np.max(np.abs(x_B - x_hat[m:]))
        prior_nz = np.count_nonzero(Hprior)
        prior_density = prior_nz / Hprior.size
        rows.append((m, diff, prior_nz, prior_density))
        print(f"  {m:>14}{diff:>28.3e}{prior_nz:>16}{prior_density*100:>11.3f}%")
    print("  结论：任意窗口长度，边缘化后的解都与全量解一致（差在 1e-12 量级）——")
    print("        丢掉老状态不是丢信息，而是把信息压缩进一个先验项。")
    print("  注意：先验项非零元恒为 4，因为它只连接『窗口第一个节点』与『终点节点』")
    print("        这一对边界（2x2 块）；占比随 m 上升只是因为保留节点变少。")
    return rows


def make_plots(H, x_true, x_hat, x_odom, e_odo, e_bat, schur_rows):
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

    # ---- fig19-01：因子图结构 + H 稀疏模式 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.2))
    show = np.arange(0, N + 1, 6)
    xs = np.arange(len(show))
    ax1.plot(xs, np.zeros(len(xs)), "o-", color="#2563eb", ms=9, lw=2, label="位姿节点 $x_i$")
    for k in range(len(show) - 1):
        ax1.annotate("", xy=(xs[k + 1], 0), xytext=(xs[k], 0),
                     arrowprops=dict(arrowstyle="-", color="#2563eb", lw=2))
    # 回环边：首尾之间画一条弧，两端用竖线连回节点，避免悬空
    for xe in (xs[0], xs[-1]):
        ax1.plot([xe, xe], [0.02, 0.42], color="#dc2626", ls=":", lw=1.2)
        ax1.plot(xe, 0.42, "o", color="#dc2626", ms=5)
    ax1.annotate("", xy=(xs[0], 0.42), xytext=(xs[-1], 0.42),
                 arrowprops=dict(arrowstyle="->", color="#dc2626", lw=2.2,
                                 connectionstyle="arc3,rad=0.32"))
    ax1.text((xs[0] + xs[-1]) / 2, 0.72, "回环因子 $x_N - x_0 = L$",
             color="#dc2626", ha="center", fontsize=11)
    ax1.text((xs[0] + xs[-1]) / 2, -0.20, "里程计因子 $x_{i+1}-x_i=u_i$",
             color="#2563eb", ha="center", fontsize=11)
    for k, i in enumerate(show):
        ax1.text(xs[k], -0.08, f"$x_{{{i}}}$", ha="center", fontsize=9, color="#1e3a8a")
    ax1.set_ylim(-0.35, 1.0)
    ax1.set_title("因子图：节点是待估状态，边是一条观测约束")
    ax1.axis("off")

    spy = (np.abs(H) > 1e-9).astype(float)
    ax2.imshow(spy, cmap="Blues", interpolation="nearest", vmin=0, vmax=1.6)
    nz = int(np.count_nonzero(spy))
    ax2.set_title(r"正规方程 $H=J^\top J$ 的稀疏模式" + "\n"
                  + f"非零元 {nz}/{H.size}（{nz/H.size*100:.2f}%），带状之外仅 2 个来自回环",
                  fontsize=11)
    ax2.set_xlabel("变量索引 $j$")
    ax2.set_ylabel("变量索引 $i$")
    fig.tight_layout()
    fig.savefig(OUT / "fig19-01-factor-graph-and-sparsity.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    # ---- fig19-02：回环把整条轨迹拉回 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.0))
    t = np.arange(N + 1)
    ax1.plot(t, e_odo, color="#dc2626", lw=2, label="开环积分误差")
    ax1.plot(t, e_bat, color="#16a34a", lw=2, label="加回环因子后误差")
    ax1.axhline(0, color="#94a3b8", ls="--", lw=1)
    ax1.fill_between(t, e_odo, e_bat, color="#fca5a5", alpha=0.25)
    ax1.set_xlabel("位姿节点索引 $i$")
    ax1.set_ylabel("位置误差 / m")
    ax1.set_title("一条回环约束，把整段轨迹一起修正")
    ax1.legend(fontsize=10)
    ax1.grid(alpha=0.3)

    corr = x_hat - x_odom
    ax2.plot(t, corr, color="#7c3aed", lw=2)
    ax2.axhline(0, color="#94a3b8", ls="--", lw=1)
    ax2.set_xlabel("位姿节点索引 $i$")
    ax2.set_ylabel("相对开环的修正量 / m")
    ax2.set_title("修正量沿轨迹平滑分摊到每个节点")
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig19-02-loop-closure-correction.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    # ---- fig19-03：边缘化一致性 + 先验 fill-in ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5.0))
    ms = [r[0] for r in schur_rows]
    raw = [r[1] for r in schur_rows]
    diffs = [max(d, 1e-16) for d in raw]
    ax1.bar([str(m) for m in ms], diffs, color="#0891b2", width=0.55)
    for k, d in enumerate(raw):
        if d <= 1e-16:
            ax1.text(k, 3e-16, "0（精确）", ha="center", va="bottom",
                     fontsize=8.5, color="#155e75")
    ax1.set_yscale("log")
    ax1.set_xlabel("被边缘化（丢掉）的老状态数 $m$")
    ax1.set_ylabel("剩余解与全量解的最大差 / m")
    ax1.set_title("Schur 补：丢得越多，解仍与全量一致")
    ax1.set_ylim(1e-16, 1e-10)
    ax1.grid(alpha=0.3, axis="y")

    dens = [r[3] * 100 for r in schur_rows]
    ax2.plot(ms, dens, "o-", color="#ea580c", lw=2, ms=8, label="先验非零占比")
    for r in schur_rows:
        ax2.annotate(f"{r[2]} 个", (r[0], r[3] * 100), textcoords="offset points",
                     xytext=(0, 8), ha="center", fontsize=8, color="#9a3412")
    ax2.set_xlabel("被边缘化（丢掉）的老状态数 $m$")
    ax2.set_ylabel(r"先验项 $H_{prior}$ 非零占比 / %")
    ax2.set_title("先验始终只有 4 个非零元，却连起窗口首尾（fill-in）")
    ax2.legend(fontsize=9)
    ax2.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(OUT / "fig19-03-marginalization-consistency.png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    print(f"\n[plot] 3 张图已写入 {OUT}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plot", action="store_true")
    args = ap.parse_args()

    x_true, u, L = make_data()
    H, b, J = build_normal(u, L, loop=True)  # noqa: F841
    H, b, x_hat, x_odom, x_noloop = exp1_sparsity(u, L)
    e_odo, e_bat = exp2_loop(u, L, x_true, x_hat, x_odom)
    schur_rows = exp3_schur(H, b, x_hat)
    if args.plot:
        make_plots(H, x_true, x_hat, x_odom, e_odo, e_bat, schur_rows)
    print("\n全部数字由本脚本实跑生成，可直接复现。")


if __name__ == "__main__":
    main()
