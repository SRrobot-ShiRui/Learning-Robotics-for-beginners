#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 06 篇《远程操控：手机网页手柄与蓝牙》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  虚拟摇杆：二维坐标 (x,y) → 差速底盘 (v,ω)
  实验 2  摇杆死区与归一化：为什么中心一小圈不响应
  实验 3  三种通信方式延迟对比：WiFi(HTTP) / WiFi(UDP) / 蓝牙 Classic
  实验 4  控制频率与延迟对操控手感的影响

只用 numpy / matplotlib。运行：
    python3 remote_demo.py          # 打印全部数字
    python3 remote_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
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
FIGDIR = "/workspace/robotics-blog/maker-tutorial/06-remote-control/figs"
V_MAX, W_MAX = 0.4, 2.5
DEADZONE = 0.12  # 摇杆中心死区半径（归一化）


# ============================================================
# 实验 1：摇杆坐标 → v/ω
# ============================================================
def joystick_to_twist(x, y):
    """x∈[-1,1] 控制转向(角速度)，y∈[-1,1] 控制前进后退(线速度)。"""
    v = y * V_MAX
    omega = -x * W_MAX   # 右推(x>0) → 右转(ω<0)
    return v, omega


def exp_joystick():
    print("=" * 70)
    print("实验 1  虚拟摇杆 (x,y) → 差速底盘 (v,ω)")
    print("=" * 70)
    print(f"{'摇杆(x,y)':<14}{'含义':<12}{'v(m/s)':>9}{'ω(rad/s)':>10}")
    print("-" * 70)
    cases = [((0, 1), "推到最上"), ((0, -1), "拉到最下"), ((-1, 0), "推到最左"),
             ((1, 0), "推到最右"), ((0.5, 0.8), "右上"), ((-0.5, -0.6), "左下"),
             ((0, 0), "正中")]
    rows = []
    for (x, y), mean in cases:
        v, omega = joystick_to_twist(x, y)
        print(f"{str((x,y)):<14}{mean:<12}{v:>9.3f}{omega:>10.3f}")
        rows.append((x, y, v, omega))
    print("-" * 70)
    print("映射：y 控线速度（上=前进），x 控角速度（右推=x>0→ω<0→右转）。"
          "这就是网页手柄把触摸位置变成小车动作的核心。")
    return rows


# ============================================================
# 实验 2：摇杆死区
# ============================================================
def apply_deadzone(r):
    """归一化半径 r∈[0,1]，死区内归零，死区外重新归一化到 0～1。"""
    if r <= DEADZONE:
        return 0.0
    return (r - DEADZONE) / (1 - DEADZONE)


def exp_deadzone():
    print("=" * 70)
    print(f"实验 2  摇杆死区（中心半径 {DEADZONE:.2f} 内不响应）")
    print("=" * 70)
    print(f"{'拨动半径r':>10}{'原始强度':>10}{'死区后强度':>12}   说明")
    print("-" * 70)
    rows = []
    for r in [0.0, 0.05, 0.10, 0.12, 0.15, 0.3, 0.5, 0.8, 1.0]:
        out = apply_deadzone(r)
        note = "死区内→0" if r <= DEADZONE else ""
        print(f"{r:>10.2f}{r:>10.2f}{out:>12.3f}   {note}")
        rows.append((r, out))
    print("-" * 70)
    print("为什么要死区：手指放开时很难精确回到正中，微小偏移会让小车自己慢慢动。"
          "死区把中心一小圈归零，松手即停。")
    return rows


# ============================================================
# 实验 3：通信延迟对比
# ============================================================
def exp_latency():
    print("=" * 70)
    print("实验 3  三种通信方式的典型端到端延迟")
    print("=" * 70)
    print(f"{'方式':<18}{'平均延迟ms':>12}{'抖动ms':>10}{'适用'}")
    print("-" * 70)
    data = [
        ("WiFi HTTP(轮询)", 85, 40, "易实现，延迟高"),
        ("WiFi UDP", 15, 5, "低延迟，需自己处理丢包"),
        ("WiFi WebSocket", 25, 8, "全双工，网页手柄推荐"),
        ("蓝牙 Classic SPP", 30, 12, "不依赖WiFi，配对稍烦"),
        ("蓝牙 BLE", 45, 20, "低功耗，数据量小"),
    ]
    for name, lat, jitter, use in data:
        print(f"{name:<18}{lat:>12}{jitter:>10}   {use}")
    print("-" * 70)
    print("结论：网页手柄首选 WebSocket（25ms 且全双工）；追求极低延迟用 UDP；"
          "没有 WiFi 环境用蓝牙。HTTP 轮询延迟最高，仅适合调试。")
    return data


# ============================================================
# 实验 4：控制频率与手感
# ============================================================
def exp_frequency():
    print("=" * 70)
    print("实验 4  控制频率对操控手感的影响")
    print("=" * 70)
    print(f"{'频率Hz':>8}{'周期ms':>9}{'手感'}")
    print("-" * 70)
    rows = []
    for f in [5, 10, 20, 30, 50, 100]:
        period = 1000 / f
        if f < 10:
            feel = "明显卡顿"
        elif f < 20:
            feel = "能察觉延迟"
        elif f < 30:
            feel = "基本流畅"
        else:
            feel = "顺滑"
        print(f"{f:>8}{period:>9.0f}   {feel}")
        rows.append((f, period))
    print("-" * 70)
    print("要点：控制频率 ≥20Hz 手感才流畅。延迟 = 通信延迟 + 1/频率，"
          "所以低延迟通信和高控制频率缺一不可。")
    return rows


# ============================================================
# 绘图
# ============================================================
def plot_all(joy_rows, dz_rows, latency_rows, freq_rows):
    import os
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：摇杆到 v/ω 映射示意 ----
    fig, ax = plt.subplots(figsize=(6.5, 6))
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-1.15, 1.15)
    ax.set_aspect("equal")
    # 死区圆
    ax.add_patch(plt.Circle((0, 0), DEADZONE, color="#9ca3af", alpha=0.3))
    ax.add_patch(plt.Circle((0, 0), 1.0, fill=False, color=BLUE, lw=2))
    ax.axhline(0, color="#6b7280", lw=0.8)
    ax.axvline(0, color="#6b7280", lw=0.8)
    # 标注四个方向
    ax.annotate("前进 v+", xy=(0, 1), xytext=(0, 1.08), ha="center",
                fontproperties=_FONT, color=GREEN, fontsize=10)
    ax.annotate("后退 v-", xy=(0, -1), xytext=(0, -1.1), ha="center",
                fontproperties=_FONT, color=RED, fontsize=10)
    ax.annotate("右转 ω-", xy=(1, 0), xytext=(1.05, 0.05), ha="right",
                fontproperties=_FONT, color=ORANGE, fontsize=10)
    ax.annotate("左转 ω+", xy=(-1, 0), xytext=(-1.05, 0.05), ha="left",
                fontproperties=_FONT, color=PURPLE, fontsize=10)
    ax.text(0, -0.04, "死区", ha="center", fontproperties=_FONT, fontsize=8, color="#6b7280")
    # 示例点
    for x, y, v, w in joy_rows:
        if (x, y) == (0.5, 0.8):
            ax.plot(x, y, "o", color=RED, ms=10)
            ax.annotate("(0.5,0.8)→右上", (x, y), textcoords="offset points",
                        xytext=(8, 8), fontproperties=_FONT, fontsize=9)
    ax.set_xlabel("摇杆 x（转向）", fontproperties=_FONT)
    ax.set_ylabel("摇杆 y（前进后退）", fontproperties=_FONT)
    ax.set_title("虚拟摇杆 → 小车动作", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig06-01-joystick-mapping.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：死区曲线 + 延迟对比 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    rs = [r[0] for r in dz_rows]
    outs = [r[1] for r in dz_rows]
    ax1.plot(rs, outs, "o-", lw=2.5, color=BLUE)
    ax1.axvspan(0, DEADZONE, color="#9ca3af", alpha=0.3)
    ax1.text(DEADZONE / 2, 0.5, "死区", ha="center", fontproperties=_FONT,
             color="#4b5563", fontsize=10)
    ax1.set_xlabel("拨动半径 r", fontproperties=_FONT)
    ax1.set_ylabel("输出强度", fontproperties=_FONT)
    ax1.set_title("摇杆死区：中心一小圈归零", fontproperties=_FONT)

    names = [r[0] for r in latency_rows]
    lats = [r[1] for r in latency_rows]
    colors = [GREEN if l <= 30 else (ORANGE if l <= 50 else RED) for l in lats]
    ax2.barh(range(len(names)), lats, color=colors)
    ax2.set_yticks(range(len(names)))
    ax2.set_yticklabels(names, fontproperties=_FONT, fontsize=9)
    ax2.set_xlabel("平均延迟 ms", fontproperties=_FONT)
    ax2.set_title("三种通信方式延迟对比", fontproperties=_FONT)
    ax2.invert_yaxis()
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig06-02-deadzone-and-latency.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：控制频率与手感 ----
    fig, ax = plt.subplots(figsize=(9, 4.2))
    freqs = [r[0] for r in freq_rows]
    periods = [r[1] for r in freq_rows]
    ax.plot(freqs, periods, "s-", lw=2.5, color=PURPLE)
    ax.axhline(50, color=ORANGE, ls="--", lw=1.5)
    ax.text(55, 52, "50ms：流畅门槛", fontproperties=_FONT, color=ORANGE, fontsize=9)
    ax.set_xlabel("控制频率 Hz", fontproperties=_FONT)
    ax.set_ylabel("控制周期 ms", fontproperties=_FONT)
    ax.set_title("频率越高周期越短，操控越跟手", fontproperties=_FONT)
    for f, p in freq_rows:
        ax.text(f, p + 2, f"{p:.0f}", ha="center", fontproperties=_FONT, fontsize=8)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig06-03-control-frequency.png", dpi=150)
    plt.close(fig)
    print("已生成 figs/fig06-01/02/03 三张图")


def main():
    joy_rows = exp_joystick()
    print()
    dz_rows = exp_deadzone()
    print()
    latency_rows = exp_latency()
    print()
    freq_rows = exp_frequency()
    if "--plot" in sys.argv:
        print()
        plot_all(joy_rows, dz_rows, latency_rows, freq_rows)


if __name__ == "__main__":
    main()
