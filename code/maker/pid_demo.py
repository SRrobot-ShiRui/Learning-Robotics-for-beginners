#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 08 篇《循迹与测速：PID 入门》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  比例控制：Kp 越大稳态误差越小（一阶对象）
  实验 2  P vs PI：积分项消掉稳态误差（一阶对象）
  实验 3  循迹收敛：D 阻尼把过冲压下来（二阶对象 + PD）
  实验 4  积分抗饱和：限幅避免恢复时猛冲（二阶对象）

只用 numpy / matplotlib。运行：
    python3 pid_demo.py          # 打印全部数字
    python3 pid_demo.py --plot   # 额外生成 figs/ 下三张图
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

BLUE, RED, GREEN, ORANGE, PURPLE = "#2563eb", "#dc2626", "#059669", "#ea580c", "#7c3aed"
FIGDIR = os.path.join(os.path.dirname(__file__), "..", "figs")

DT = 0.01          # 仿真步长 10ms，对应 100Hz 控制周期
TAU = 0.20         # 一阶对象时间常数


def first_order(kp, ki=0.0, kd=0.0, t_end=3.0):
    """一阶对象 y'=(u-y)/TAU，单位阶跃给定。微分用输出变化率，避免阶跃冲击。"""
    n = int(t_end / DT)
    t = np.linspace(0, t_end, n)
    y, v = 0.0, 0.0
    integ = 0.0
    out = []
    for _ in range(n):
        e = 1.0 - y
        integ += e * DT
        deriv = -v                       # e 的导数 = -y 的导数（给定恒定）
        u = kp * e + ki * integ + kd * deriv
        u = np.clip(u, -5, 5)
        v = (u - y) / TAU                # 记住变化率供下步微分用
        y += v * DT
        out.append(y)
    return t, np.array(out)


def second_order(kp, ki=0.0, kd=0.0, x0=0.08, t_end=3.0,
                 m=1.0, c=0.6, i_limit=None, ref_switch=None):
    """二阶对象 m*x''+c*x'=u，PD/PID 控制 x→0（或给定切换）。

    ref_switch: (t_switch, 新给定)，用于抗饱和实验的恢复段。
    """
    n = int(t_end / DT)
    t = np.linspace(0, t_end, n)
    x, v = x0, 0.0
    integ = 0.0
    out = []
    for k in range(n):
        r = 0.0
        if ref_switch and t[k] >= ref_switch[0]:
            r = ref_switch[1]
        e = r - x
        integ += e * DT
        if i_limit is not None:
            integ = np.clip(integ, -i_limit, i_limit)
        u = kp * e + ki * integ + kd * (-v)
        u = np.clip(u, -8, 8)
        v += (u - c * v) / m * DT
        x += v * DT
        out.append(x)
    return t, np.array(out)


def metrics(t, y, target=1.0):
    ss = y[-1]
    e_ss = abs(target - ss)
    overshoot = max(0.0, (y.max() - target)) * 100
    return e_ss, overshoot, ss


def exp1():
    print("=" * 70)
    print("实验 1  比例控制：Kp 与稳态误差（一阶对象）")
    print("-" * 70)
    print("理论上纯 P 对单位阶跃的稳态误差 = 1/(1+Kp)")
    rows = []
    for kp in [1, 3, 9]:
        t, y = first_order(kp)
        e_ss, ov, ss = metrics(t, y)
        theory = 1.0 / (1 + kp)
        rows.append((kp, e_ss, theory, ov))
        print(f"Kp={kp:>2}: 稳态输出={ss:.3f}, 稳态误差={e_ss:.3f}（理论 {theory:.3f}）, 超调={ov:.1f}%")
    print("要点：Kp 越大误差越小，但始终消不掉；单靠 P 无法做到零误差。")
    return rows


def exp2():
    print("=" * 70)
    print("实验 2  P vs PI：积分消掉稳态误差（一阶对象）")
    print("-" * 70)
    configs = [
        ("P  (Kp=9)",      dict(kp=9)),
        ("PI (Kp=6,Ki=4)", dict(kp=6, ki=4)),
        ("PI (Kp=6,Ki=8)", dict(kp=6, ki=8)),
    ]
    curves = []
    for name, kw in configs:
        t, y = first_order(**kw)
        e_ss, ov, ss = metrics(t, y)
        curves.append((name, t, y))
        print(f"{name:<18}: 稳态误差={e_ss:.4f}, 超调={ov:.1f}%")
    print("要点：加积分后稳态误差趋近 0；但积分越强，超调越大、越容易振荡。")
    return curves


def exp3():
    print("=" * 70)
    print("实验 3  循迹收敛：D 阻尼压过冲（二阶对象，初始偏差 8cm）")
    print("-" * 70)
    curves = []
    for name, kd in [("P-only (Kp=12)", 0.0), ("PD (Kp=12,Kd=4)", 4.0)]:
        t, x = second_order(12.0, kd=kd, x0=0.08)
        overshoot = abs(x.min()) * 100
        mask = np.abs(x) > 0.005
        settle = t[mask][-1] if mask.any() else 0.0
        curves.append((name, t, x))
        print(f"{name:<20}: 反向过冲={overshoot:.2f}cm, 收敛到±0.5cm用时={settle:.2f}s, 终点={x[-1]*100:.3f}cm")
    print("要点：同样 Kp，加了 D 把过冲压小、收敛更快——D 提供阻尼。")
    return curves


def windup(kp, ki, i_limit, t_end=5.0, u_max=1.0):
    """经典积分饱和：前 2s 给定 r=3（执行器够不到，u 顶死在 u_max），
    2s 后给定回 r=0.5（远低于上限，能看出积分过冲）。一阶对象 y'=(u-y)/TAU。"""
    n = int(t_end / DT)
    t = np.linspace(0, t_end, n)
    y, integ = 0.0, 0.0
    out = []
    for k in range(n):
        r = 3.0 if t[k] < 2.0 else 0.5
        e = r - y
        integ += e * DT
        if i_limit is not None:
            integ = np.clip(integ, -i_limit, i_limit)
        u = kp * e + ki * integ
        u = np.clip(u, -u_max, u_max)     # 执行器饱和
        y += (u - y) / TAU * DT
        out.append(y)
    return t, np.array(out)


def exp4():
    print("=" * 70)
    print("实验 4  积分抗饱和：限幅避免恢复时猛冲（一阶对象）")
    print("-" * 70)
    print("前 2s 给定 r=3（执行器上限 1 够不到，积分持续累积）；2s 后 r 回 0.5。")
    res = {}
    for name, lim in [("无限幅", None), ("限幅0.15", 0.15)]:
        t, y = windup(2.0, 5.0, lim, t_end=9.0)
        seg = y[t >= 2.0]
        over = (seg.max() - 0.5) * 100
        y_at5 = y[np.argmin(np.abs(t - 5.0))]     # 恢复 5s 后的输出
        res[name] = (t, y)
        print(f"{name:<10}: 恢复段峰值超调={over:.1f}%, 恢复5s后输出={y_at5:.3f}（目标0.5）")
    print("要点：不限幅时积分攒过头，恢复后长时间顶在饱和值退不回来；限幅后很快回到目标。")
    return res


def plot_exp1(rows):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5))
    colors = [BLUE, ORANGE, RED]
    for (kp, _e, _th, _ov), c in zip(rows, colors):
        t, y = first_order(kp)
        ax1.plot(t, y, lw=2, color=c, label=f"Kp={kp}")
    ax1.axhline(1.0, ls="--", color="#94a3b8")
    ax1.set_xlabel("时间 (s)", fontproperties=_FONT)
    ax1.set_ylabel("输出 y", fontproperties=_FONT)
    ax1.set_title("不同 Kp 的阶跃响应", fontproperties=_FONT)
    ax1.legend(frameon=False)
    kps = [r[0] for r in rows]
    errs = [r[1] for r in rows]
    bars = ax2.bar([str(k) for k in kps], errs, color=colors, width=0.6)
    for b, e in zip(bars, errs):
        ax2.text(b.get_x() + b.get_width()/2, e + 0.01, f"{e:.2f}",
                 ha="center", fontproperties=_FONT, fontsize=9)
    ax2.set_ylabel("稳态误差", fontproperties=_FONT)
    ax2.set_title("Kp 越大误差越小", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig08-01-kp-and-error.png", dpi=150)
    print("已生成 fig08-01-kp-and-error.png")


def plot_exp2(curves):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    colors = [BLUE, ORANGE, GREEN]
    for (name, t, y), c in zip(curves, colors):
        ax.plot(t, y, lw=2, color=c, label=name)
    ax.axhline(1.0, ls="--", color="#94a3b8")
    ax.set_xlabel("时间 (s)", fontproperties=_FONT)
    ax.set_ylabel("输出 y", fontproperties=_FONT)
    ax.set_title("P / PI 整定对比：积分消误差", fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig08-02-p-pi-pid.png", dpi=150)
    print("已生成 fig08-02-p-pi-pid.png")


def plot_exp3(curves):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    colors = [RED, GREEN]
    for (name, t, x), c in zip(curves, colors):
        ax.plot(t, x * 100, lw=2, color=c, label=name)
    ax.axhline(0, ls="--", color="#94a3b8")
    ax.axhline(0.5, ls=":", color=BLUE, lw=1.2)
    ax.axhline(-0.5, ls=":", color=BLUE, lw=1.2)
    ax.set_xlabel("时间 (s)", fontproperties=_FONT)
    ax.set_ylabel("横向偏差 (cm)", fontproperties=_FONT)
    ax.set_title("循迹收敛：D 阻尼压过冲", fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig08-03-line-convergence.png", dpi=150)
    print("已生成 fig08-03-line-convergence.png")


if __name__ == "__main__":
    r1 = exp1()
    r2 = exp2()
    r3 = exp3()
    exp4()
    if "--plot" in sys.argv:
        print("-" * 70)
        plot_exp1(r1)
        plot_exp2(r2)
        plot_exp3(r3)
