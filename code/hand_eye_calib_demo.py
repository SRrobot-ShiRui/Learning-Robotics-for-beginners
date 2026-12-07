#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
第 24 篇配套代码：手眼标定的误差都藏在哪。

只依赖 numpy / matplotlib。全部数字来自本脚本实跑。

模型：眼在手上（eye-in-hand）的经典方程 A X = X B
  - A：机器人末端两次位姿之间的相对运动（来自关节编码器 + 正运动学）
  - B：相机两次观测之间的相对运动（来自标定板角点）
  - X：待求的「相机 ↔ 末端」固定变换
  拆成旋转 R_A R_X = R_X R_B 与平移 (R_A - I) t_X = R_X t_B - t_A，
  旋转用四元数线性系统 + SVD 求零空间，平移用最小二乘。

四组可复算的实验（每组都固定一组运动样本，重复多次独立噪声试验取 RMS，
避免单次随机噪声左右结论）：
  1. 角点像素噪声 σ 扫描 → 标定出的旋转/平移误差。
  2. 标定位姿样本数 N 与旋转轴覆盖（激励充分 / 只绕一个轴）→ 可辨识性与误差。
  3. 误差传播：抓取点离标定原点越远，旋转误差被杠杆放得越大。
  4. 误差来源分解：噪声只加在 A（编码器/FK）、只加在 B（视觉）、或两边都加。

像素噪声到位姿噪声的换算系数与抓取容差均为便于核对的量级假设，
不对应任何具体相机、机器人或标定板。

运行：
  python3 hand_eye_calib_demo.py
  python3 hand_eye_calib_demo.py --plot
"""
import sys
from pathlib import Path

import numpy as np

FIG_DIR = Path(__file__).resolve().parent.parent / "figs"
SEED = 20261207

SIG_T_PER_PX = 1.5e-3      # 每像素噪声折算的平移噪声，m
SIG_ROT_PER_PX = 1.2e-2   # 每像素噪声折算的旋转噪声，rad
GRASP_TOL_MM = 5.0        # 抓取容差 mm
REPEAT = 40               # 每个配置的独立噪声试验次数


# ---------------------------------------------------------------------------
# 四元数 / 旋转矩阵的小工具，约定 q = (w, x, y, z)
# ---------------------------------------------------------------------------
def quat_axis_angle(axis, angle):
    a = np.asarray(axis, dtype=float)
    a /= np.linalg.norm(a)
    return np.concatenate([[np.cos(angle / 2)], np.sin(angle / 2) * a])


def rot_quat(q):
    w, x, y, z = q / np.linalg.norm(q)
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
        [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
        [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
    ])


def quat_rot(R):
    tr = np.trace(R)
    if tr > 0:
        s = np.sqrt(tr + 1.0) * 2
        q = np.array([0.25 * s, (R[2, 1] - R[1, 2]) / s,
                      (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s])
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = np.array([(R[2, 1] - R[1, 2]) / s, 0.25 * s,
                      (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s])
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = np.array([(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s,
                      0.25 * s, (R[1, 2] + R[2, 1]) / s])
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = np.array([(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s,
                      (R[1, 2] + R[2, 1]) / s, 0.25 * s])
    return q / np.linalg.norm(q)


def qleft(q):
    w, x, y, z = q
    return np.array([[w, -x, -y, -z], [x, w, -z, y],
                     [y, z, w, -x], [z, -y, x, w]])


def qright(q):
    w, x, y, z = q
    return np.array([[w, -x, -y, -z], [x, w, z, -y],
                     [y, -z, w, x], [z, y, -x, w]])


def make_true_X():
    RX = rot_quat(quat_axis_angle([0.3, 0.5, 0.8], 0.7))
    tX = np.array([0.08, -0.05, 0.12])
    return RX, tX


def make_motions(n, rng, same_axis=False):
    """生成 n 组末端相对运动 A；由 X 真值算出对应的相机运动 B。"""
    RX, tX = make_true_X()
    RXt = RX.T
    As, Bs = [], []
    for _ in range(n):
        if same_axis:
            axis = np.array([0.0, 0.0, 1.0])       # 激励不足：全绕同一根轴转
        else:
            axis = rng.normal(size=3)
        ang = rng.uniform(0.2, 1.2)
        RA = rot_quat(quat_axis_angle(axis, ang))
        tA = rng.uniform(-0.25, 0.25, 3)
        RB = RXt @ RA @ RX
        tB = RXt @ (RA @ tX + tA - tX)
        As.append((RA, tA))
        Bs.append((RB, tB))
    return As, Bs


def perturb(R, t, sig_px, rng):
    """给一个位姿加噪声：旋转小扰动 + 平移高斯。"""
    st = SIG_T_PER_PX * sig_px
    sr = SIG_ROT_PER_PX * sig_px
    dq = quat_axis_angle(rng.normal(size=3), abs(rng.normal(0.0, sr)))
    return rot_quat(dq) @ R, t + rng.normal(0.0, st, 3)


def add_noise(As, Bs, sig_px, rng, on_a=True, on_b=True):
    na, nb = [], []
    for (RA, tA), (RB, tB) in zip(As, Bs):
        na.append(perturb(RA, tA, sig_px, rng) if on_a else (RA, tA))
        nb.append(perturb(RB, tB, sig_px, rng) if on_b else (RB, tB))
    return na, nb


def calibrate(As, Bs):
    """Tsai 风格分离求解：旋转 SVD 求零空间，平移最小二乘。"""
    S = []
    for (RA, _), (RB, _) in zip(As, Bs):
        S.append(qleft(quat_rot(RA)) - qright(quat_rot(RB)))
    S = np.vstack(S)
    _, sv, Vt = np.linalg.svd(S)
    RX = rot_quat(Vt[-1])
    M, c = [], []
    for (RA, tA), (RB, tB) in zip(As, Bs):
        M.append(RA - np.eye(3))
        c.append(RX @ tB - tA)
    tX = np.linalg.lstsq(np.vstack(M), np.concatenate(c), rcond=None)[0]
    ident = sv[-2] if len(sv) >= 2 else 0.0    # 最小非零奇异值：越小越难辨识
    return RX, tX, ident


def rot_err_deg(Ra, Rb):
    c = (np.trace(Ra.T @ Rb) - 1.0) / 2.0
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def trans_err_mm(ta, tb):
    return np.linalg.norm(ta - tb) * 1000.0


def rms_case(sig_px, n, seed, same_axis=False, on_a=True, on_b=True, repeat=REPEAT):
    """固定一组运动样本，重复 repeat 次独立噪声试验，返回 RMS 误差与平均可辨识度。"""
    rng = np.random.default_rng(seed)
    As, Bs = make_motions(n, rng, same_axis=same_axis)
    RX, tX = make_true_X()
    ers, ets, ids = [], [], []
    for _ in range(repeat):
        na, nb = add_noise(As, Bs, sig_px, rng, on_a=on_a, on_b=on_b)
        Rh, th, ident = calibrate(na, nb)
        ers.append(rot_err_deg(Rh, RX))
        ets.append(trans_err_mm(th, tX))
        ids.append(ident)
    return (float(np.sqrt(np.mean(np.square(ers)))),
            float(np.sqrt(np.mean(np.square(ets)))),
            float(np.mean(ids)))


def exp1_noise():
    print("=" * 76)
    print("实验 1  角点像素噪声 σ → 标定误差（N=20，每组重复 40 次取 RMS）")
    print("=" * 76)
    print(f"  换算：σ_t = {SIG_T_PER_PX*1000:.2f} mm/px，"
          f"σ_rot = {np.degrees(SIG_ROT_PER_PX):.4f}°/px")
    rows = []
    for px in [0.1, 0.25, 0.5, 1.0, 2.0, 4.0]:
        er, et, _ = rms_case(px, 20, SEED + 1)
        rows.append((px, er, et))
        print(f"  σ={px:5.2f} px  旋转误差 RMS={er:8.4f}°  平移误差 RMS={et:8.3f} mm")
    print(f"  噪声从 {rows[0][0]} 到 {rows[-1][0]} px（×{rows[-1][0]/rows[0][0]:.0f}），"
          f"平移误差 {rows[0][2]:.3f} → {rows[-1][2]:.3f} mm")
    return np.array(rows)


def exp2_excitation():
    print()
    print("=" * 76)
    print("实验 2  样本数 N 与旋转轴覆盖：多采样本救不了激励不足")
    print("=" * 76)
    rows = []
    for n in [4, 8, 16, 32, 64]:
        er_ok, _, id_ok = rms_case(1.0, n, SEED + 2, same_axis=False)
        er_bad, _, id_bad = rms_case(1.0, n, SEED + 3, same_axis=True)
        rows.append((n, er_ok, id_ok, er_bad, id_bad))
        print(f"  N={n:3d}  充分激励 旋转误差={er_ok:7.4f}° 可辨识度={id_ok:7.4f} | "
              f"只绕一轴 旋转误差={er_bad:7.3f}° 可辨识度={id_bad:7.4f}")
    print(f"  N 从 4 到 64：充分激励误差 {rows[0][1]:.4f}° → {rows[-1][1]:.4f}°"
          f"（降到 {rows[-1][1]/rows[0][1]*100:.1f}%）；"
          f"只绕一轴始终在 {min(r[3] for r in rows):.1f}°~{max(r[3] for r in rows):.1f}°")
    return np.array(rows)


def exp3_propagation():
    print()
    print("=" * 76)
    print("实验 3  误差传播：抓取点离标定原点越远，旋转误差被杠杆放大")
    print("=" * 76)
    rng = np.random.default_rng(SEED + 4)
    As, Bs = make_motions(20, rng)
    RX, tX = make_true_X()
    ds = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8]
    acc = {d: [] for d in ds}
    ers = []
    for _ in range(REPEAT):
        na, nb = add_noise(As, Bs, 2.0, rng)
        Rh, th, _ = calibrate(na, nb)
        dR, dt = Rh - RX, th - tX
        ers.append(rot_err_deg(Rh, RX))
        for d in ds:
            acc[d].append(np.linalg.norm(dR @ np.array([d, 0.0, 0.0]) + dt) * 1000.0)
    print(f"  σ=2.0 px，重复 {REPEAT} 次；本次标定旋转误差 RMS = "
          f"{np.sqrt(np.mean(np.square(ers))):.4f}°")
    rows = []
    for d in ds:
        e = float(np.sqrt(np.mean(np.square(acc[d]))))
        rows.append((d, e))
        print(f"  距离 {d:.1f} m  抓取点误差 RMS={e:7.3f} mm  "
              f"{'超出容差' if e > GRASP_TOL_MM else '容差内'}")
    over = [r for r in rows if r[1] > GRASP_TOL_MM]
    if over:
        print(f"  首次超出 ±{GRASP_TOL_MM:.0f} mm 容差：距离 {over[0][0]:.1f} m")
    else:
        print(f"  本参数下 {ds[-1]:.1f} m 内仍在容差内")
    return np.array(rows)


def exp4_sources():
    print()
    print("=" * 76)
    print("实验 4  误差来源分解：噪声加在 A（编码器/FK）还是 B（视觉角点）")
    print("=" * 76)
    cases = {}
    for name, (oa, ob) in {"仅 A 有噪声": (True, False),
                            "仅 B 有噪声": (False, True),
                            "A、B 都有": (True, True)}.items():
        er, et, _ = rms_case(1.0, 20, SEED + 5, on_a=oa, on_b=ob)
        cases[name] = (er, et)
        print(f"  {name:12s}  旋转误差 RMS={er:8.4f}°  平移误差 RMS={et:8.3f} mm")
    tot = cases["A、B 都有"][1]
    print(f"  按平移误差占比：仅 A {cases['仅 A 有噪声'][1]/tot*100:.1f}%，"
          f"仅 B {cases['仅 B 有噪声'][1]/tot*100:.1f}%（含耦合，非简单相加）")
    return cases


def make_plots(r1, r2, r3p, cases):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    cjk = [f.name for f in font_manager.fontManager.ttflist if "Noto Sans CJK" in f.name]
    plt.rcParams["font.sans-serif"] = cjk + ["DejaVu Sans"]
    plt.rcParams["axes.unicode_minus"] = False
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    ORANGE, BLUE, GREEN, RED = "#ea580c", "#2563eb", "#16a34a", "#dc2626"

    # 图 1：噪声扫描 + 激励/样本数
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    ax0.plot(r1[:, 0], r1[:, 2], "-o", color=ORANGE, linewidth=2, markersize=6, label="平移误差 (mm)")
    ax0.set_xlabel("角点噪声 $\\sigma$ (px)", fontsize=11)
    ax0.set_ylabel("平移误差 (mm)", fontsize=11, color=ORANGE)
    ax0.tick_params(axis="y", labelcolor=ORANGE)
    ax2 = ax0.twinx()
    ax2.plot(r1[:, 0], r1[:, 1], "-s", color=BLUE, linewidth=2, markersize=6, label="旋转误差 (°)")
    ax2.set_ylabel("旋转误差 (°)", fontsize=11, color=BLUE)
    ax2.tick_params(axis="y", labelcolor=BLUE)
    ax0.set_title("噪声越大，标定误差越大", fontsize=13, fontweight="bold")
    ax0.grid(alpha=0.3)
    lines = ax0.get_lines() + ax2.get_lines()
    ax0.legend(lines, [l.get_label() for l in lines], fontsize=9.5, loc="upper left")

    ax1.plot(r2[:, 0], r2[:, 1], "-o", color=GREEN, linewidth=2, markersize=6, label="充分激励 旋转误差")
    ax1.plot(r2[:, 0], r2[:, 3], "-s", color=RED, linewidth=2, markersize=6, label="只绕一轴 旋转误差")
    ax1.set_yscale("log")
    ax1.set_xlabel("标定位姿样本数 $N$", fontsize=11)
    ax1.set_ylabel("旋转误差 (°, 对数轴)", fontsize=11)
    ax1.set_title("多采样本救不了「只绕一根轴转」", fontsize=13, fontweight="bold")
    ax1.legend(fontsize=9.5)
    ax1.grid(alpha=0.3, which="both")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig24-01-noise-and-excitation.png", dpi=150)
    plt.close(fig)

    # 图 2：误差传播 + 来源分解
    fig, (ax0, ax1) = plt.subplots(1, 2, figsize=(13.5, 5.2))
    ax0.plot(r3p[:, 0], r3p[:, 1], "-o", color=ORANGE, linewidth=2, markersize=6,
             label="抓取点误差 RMS")
    ax0.axhline(GRASP_TOL_MM, color=RED, linestyle="--", linewidth=1.8,
                label=f"抓取容差 ±{GRASP_TOL_MM:.0f} mm")
    ax0.fill_between(r3p[:, 0], 0, GRASP_TOL_MM, color=GREEN, alpha=0.08)
    ax0.set_xlabel("抓取点离标定原点的距离 (m)", fontsize=11)
    ax0.set_ylabel("抓取点误差 (mm)", fontsize=11)
    ax0.set_title("旋转误差被距离杠杆放大", fontsize=13, fontweight="bold")
    ax0.legend(fontsize=9.5)
    ax0.grid(alpha=0.3)
    ax0.set_ylim(0, max(max(r3p[:, 1]), GRASP_TOL_MM) * 1.2)

    names = list(cases.keys())
    vals = [cases[k][1] for k in names]
    bars = ax1.bar(names, vals, color=[BLUE, ORANGE, GREEN], width=0.55)
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width() / 2, v + max(vals) * 0.02, f"{v:.2f} mm",
                 ha="center", fontsize=10)
    ax1.set_ylabel("平移误差 RMS (mm)", fontsize=11)
    ax1.set_title("误差来源：视觉与编码器各占多少", fontsize=13, fontweight="bold")
    ax1.grid(axis="y", alpha=0.3)
    ax1.set_ylim(0, max(vals) * 1.18)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "fig24-02-propagation-and-sources.png", dpi=150)
    plt.close(fig)
    print(f"\n2 张图已写入 {FIG_DIR}")


if __name__ == "__main__":
    r1 = exp1_noise()
    r2 = exp2_excitation()
    r3p = exp3_propagation()
    cases = exp4_sources()
    if "--plot" in sys.argv:
        make_plots(r1, r2, r3p, cases)
