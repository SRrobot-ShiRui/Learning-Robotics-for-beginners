#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 11 篇《建图与定位：SLAM 入门》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  里程计漂移：只靠轮子积分，位置误差随路程累积
  实验 2  粒子滤波定位：一堆粒子如何收敛到真实位置
  实验 3  栅格地图更新：声呐/雷达读数如何更新占据概率
  实验 4  回环 correction：回到原点时误差被拉回多少

只用 numpy / matplotlib。运行：
    python3 slam_demo.py          # 打印全部数字
    python3 slam_demo.py --plot   # 额外生成 figs/ 下三张图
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

plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.fontset"] = "dejavusans"
if _FONT is not None:
    plt.rcParams["font.family"] = _FONT.get_name()

BLUE, RED, GREEN, ORANGE, PURPLE = "#2563eb", "#dc2626", "#059669", "#ea580c", "#7c3aed"
FIGDIR = os.path.join(os.path.dirname(__file__), "..", "figs")


def exp1():
    print("=" * 70)
    print("实验 1  里程计漂移：只靠轮子，误差越攒越大")
    print("-" * 70)
    # 真实走正方形 4 边各 5m（每边 100 步 × 5cm，边与边之间转 90°）
    # 轮子有 2% 里程误差 + 每步 0.1° 航向漂移
    rng = np.random.default_rng(7)
    steps_per_side = 100
    step = 0.05                       # 每步 5cm
    x, y, theta = 0.0, 0.0, 0.0
    path = [(x, y)]
    for side in range(4):
        for _ in range(steps_per_side):
            d = step * (1 + 0.02)     # 里程高估 2%
            theta += np.deg2rad(0.1)  # 航向每步漂 0.1°
            x += d * np.cos(theta)
            y += d * np.sin(theta)
            path.append((x, y))
        theta += np.pi / 2            # 走完一条边转 90° 进入下一条
    path = np.array(path)
    end_err = np.hypot(path[-1, 0], path[-1, 1])  # 应回到原点
    print(f"真值：走 4 边各 5m 回到原点 (0,0)")
    print(f"里程计终点：({path[-1,0]:.2f}, {path[-1,1]:.2f})，回环误差 {end_err:.2f}m")
    print("要点：轮子读数有系统误差，没有外部观测修正，位置必然越飘越远。")
    return path, end_err


def exp2():
    print("=" * 70)
    print("实验 2  粒子滤波定位：一堆粒子收敛到真值")
    print("-" * 70)
    rng = np.random.default_rng(42)
    true_pos = np.array([3.0, 2.0])
    n = 500
    # 初始：粒子均匀撒在 10×10 区域，均值靠近 (0,0)，离真值约 3.6m
    parts = rng.uniform(-5, 5, size=(n, 2))
    err0 = np.linalg.norm(parts.mean(axis=0) - true_pos)
    errs = [err0]                        # 记录更新前的初始误差
    for it in range(20):
        # 预测：加运动噪声
        parts += rng.normal(0, 0.3, size=(n, 2))
        # 更新：按到真值的距离算权重（模拟观测）
        dist = np.linalg.norm(parts - true_pos, axis=1)
        w = np.exp(-dist**2 / (2 * 0.8**2))
        w /= w.sum()
        # 重采样
        idx = rng.choice(n, size=n, p=w)
        parts = parts[idx]
        errs.append(np.linalg.norm(parts.mean(axis=0) - true_pos))
    print(f"真值位置 ({true_pos[0]},{true_pos[1]})")
    print(f"初始估计误差 {errs[0]:.2f}m（粒子瞎撒）→ 20 次更新后 {errs[-1]:.2f}m")
    print(f"粒子云标准差: {parts.std(axis=0).round(3)}（越小越收敛）")
    print("要点：粒子越聚越拢，均值逼近真值——这就是定位的'猜+校正'。")
    return parts, true_pos, errs


def exp3():
    print("=" * 70)
    print("实验 3  栅格地图：读数如何更新占据概率")
    print("-" * 70)
    # 用 log-odds 更新：命中 +0.4，空闲 -0.4，超过阈值判为障碍
    grid = np.zeros((10, 10))
    hits = [(3, 5), (3, 6), (4, 5), (4, 6), (7, 2), (7, 3)]  # 观测到的障碍
    frees = [(i, j) for i in range(10) for j in range(10) if (i, j) not in hits]
    for (i, j) in hits:
        grid[i, j] += 0.9      # 多次命中，log-odds 升高
        grid[i, j] += 0.9
    for (i, j) in frees:
        grid[i, j] -= 0.1
    occupied = grid > 0.5
    print(f"障碍格数（log-odds>0.5）: {occupied.sum()}")
    print(f"命中 6 个格子，重复观测的格子 log-odds 达 {grid[3,5]:.2f}")
    print(f"空地格子 log-odds 降到 {grid[0,0]:.2f}（确定为空）")
    print("要点：用 log-odds 累加，观测越多越确定；阈值以上画成墙。")
    return grid, occupied


def exp4():
    print("=" * 70)
    print("实验 4  回环 correction：回到原点把误差拉回来")
    print("-" * 70)
    # 模拟：里程计误差随时间增长，检测到回环时把误差按比例修正
    rng = np.random.default_rng(1)
    t = np.arange(0, 60, 1.0)
    err = 0.05 * t + rng.normal(0, 0.02, len(t))   # 线性漂移
    before = err[30]                                # 回环检测瞬间的误差
    err[30:] -= before * 0.85                       # 检测到来过这里，修正 85%
    after = err[30]                                 # 修正后瞬间
    print(f"回环前误差 {before:.2f}m（30 步 × 5cm/步）")
    print(f"回环修正瞬间 {after:.2f}m（一次拉回 {before:.2f}m 的 85%）")
    print(f"此后若不再回环，误差重新累积，60 步时约 {err[-1]:.2f}m")
    print("要点：回环检测是 SLAM 的灵魂——认出'我来过这里'，把攒下的误差一次还清。")
    return t, err


def plot_exp1(path, end_err):
    fig, ax = plt.subplots(figsize=(6.5, 6.5))
    ax.plot(path[:, 0], path[:, 1], lw=2, color=BLUE, label="里程计轨迹")
    # 真值正方形
    sq = np.array([[0, 0], [5, 0], [5, 5], [0, 5], [0, 0]])
    ax.plot(sq[:, 0], sq[:, 1], ls="--", color=GREEN, lw=2, label="真实路径")
    ax.scatter([0], [0], c=GREEN, s=60, zorder=3)
    ax.scatter([path[-1, 0]], [path[-1, 1]], c=RED, s=80, marker="x", linewidths=2, zorder=4)
    ax.set_xlabel("x (m)", fontproperties=_FONT)
    ax.set_ylabel("y (m)", fontproperties=_FONT)
    ax.set_title(f"里程计漂移：终点偏离 {end_err:.2f}m", fontproperties=_FONT)
    ax.legend(frameon=False)
    ax.axis("equal")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig11-01-odometry-drift.png", dpi=150)
    print("已生成 fig11-01-odometry-drift.png")


def plot_exp2(parts, true_pos, errs):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    ax1.scatter(parts[:, 0], parts[:, 1], s=6, alpha=0.4, color=BLUE)
    ax1.scatter([true_pos[0]], [true_pos[1]], c=RED, s=100, marker="*", zorder=5, label="真值")
    ax1.set_xlabel("x (m)", fontproperties=_FONT)
    ax1.set_ylabel("y (m)", fontproperties=_FONT)
    ax1.set_title("粒子收敛到真值", fontproperties=_FONT)
    ax1.legend(frameon=False)
    ax1.axis("equal")
    ax2.plot(range(1, len(errs)+1), errs, lw=2, color=GREEN)
    ax2.set_xlabel("更新次数", fontproperties=_FONT)
    ax2.set_ylabel("估计误差 (m)", fontproperties=_FONT)
    ax2.set_title("误差逐次下降", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig11-02-particle-filter.png", dpi=150)
    print("已生成 fig11-02-particle-filter.png")


def plot_exp3(grid, occupied):
    fig, ax = plt.subplots(figsize=(6, 5.5))
    ax.imshow(occupied.astype(int), cmap="Greys", origin="lower")
    for i in range(10):
        for j in range(10):
            ax.text(j, i, f"{grid[i,j]:.1f}", ha="center", va="center",
                    color=RED if occupied[i, j] else "#94a3b8", fontsize=7)
    ax.set_title("栅格占据地图（log-odds）", fontproperties=_FONT)
    ax.set_xlabel("x (格)", fontproperties=_FONT)
    ax.set_ylabel("y (格)", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig11-03-grid-map.png", dpi=150)
    print("已生成 fig11-03-grid-map.png")


if __name__ == "__main__":
    path, err = exp1()
    parts, tp, errs = exp2()
    grid, occ = exp3()
    exp4()
    if "--plot" in sys.argv:
        print("-" * 70)
        plot_exp1(path, err)
        plot_exp2(parts, tp, errs)
        plot_exp3(grid, occ)
