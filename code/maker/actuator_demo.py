#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 03 篇《Hello Actuator：电机与舵机点兵》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  PWM 占空比与直流电机稳态转速（含死区）
  实验 2  舵机 50Hz PWM：脉宽 500～2500µs 到角度的映射
  实验 3  TB6612 真值表：IN1/IN2/PWM 如何决定转向与刹车
  实验 4  PWM 频率对电机噪音与舵机兼容性的影响

只用 numpy / matplotlib。运行：
    python3 actuator_demo.py          # 打印全部数字
    python3 actuator_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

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
FIGDIR = "/workspace/robotics-blog/maker-tutorial/03-hello-actuator/figs"

# ============================================================
# 实验 1：PWM 占空比 vs 直流电机稳态转速
# ============================================================
# 简化模型：占空比 d 在 [0,1]，死区 0.15，超过死区后转速近似线性到满速
DEADZONE = 0.15
MAX_RPM = 120.0  # 减速电机输出轴满速约 120 rpm


def motor_rpm(duty):
    """占空比 d -> 稳态转速 rpm，含死区。"""
    if duty <= DEADZONE:
        return 0.0
    return MAX_RPM * (duty - DEADZONE) / (1.0 - DEADZONE)


def exp_pwm_rpm():
    print("=" * 68)
    print(f"实验 1  PWM 占空比 → 电机稳态转速（死区 {DEADZONE:.0%}，满速 {MAX_RPM:.0f} rpm）")
    print("=" * 68)
    print(f"{'占空比':>8}{'转速rpm':>10}   说明")
    print("-" * 68)
    for d in [0, 0.05, 0.10, 0.15, 0.20, 0.30, 0.50, 0.70, 0.90, 1.0]:
        rpm = motor_rpm(d)
        note = "死区内，不转" if d <= DEADZONE else ""
        print(f"{d:>8.0%}{rpm:>10.1f}   {note}")
    print("-" * 68)
    print(f"读法：占空比低于 {DEADZONE:.0%} 电机克服不了静摩擦，不转；"
          f"50% 占空比约 {motor_rpm(0.5):.1f} rpm，不是满速一半——这就是死区带来的非线性。")
    return [(d, motor_rpm(d)) for d in np.linspace(0, 1, 51)]


# ============================================================
# 实验 2：舵机角度映射
# ============================================================
# SG90：50Hz(周期20ms)，脉宽 500µs=0°，1500µs=90°(中立)，2500µs=180°
SERVO_MIN_US, SERVO_MID_US, SERVO_MAX_US = 500, 1500, 2500
SERVO_MIN_DEG, SERVO_MAX_DEG = 0, 180


def pulse_to_angle(us):
    """脉宽 us -> 角度。"""
    frac = (us - SERVO_MID_US) / (SERVO_MAX_US - SERVO_MID_US)
    return 90 + frac * 90


def angle_to_duty(deg):
    """角度 -> 占空比（50Hz 下，脉宽/20000µs）。"""
    us = SERVO_MIN_US + (deg - SERVO_MIN_DEG) / (SERVO_MAX_DEG - SERVO_MIN_DEG) * (
        SERVO_MAX_US - SERVO_MIN_US)
    return us / 20000.0


def exp_servo():
    print("=" * 68)
    print("实验 2  舵机 SG90：脉宽 → 角度（50Hz，周期 20ms）")
    print("=" * 68)
    print(f"{'脉宽µs':>8}{'角度°':>8}{'占空比':>10}   说明")
    print("-" * 68)
    for us, note in [(500, "0° 极限"), (1000, "45°"), (1500, "90° 中立位"),
                     (2000, "135°"), (2500, "180° 极限")]:
        print(f"{us:>8}{pulse_to_angle(us):>8.0f}{angle_to_duty(pulse_to_angle(us)):>10.2%}   {note}")
    print("-" * 68)
    print("要点：中立位 1500µs = 90°，占空比仅 7.5%。舵机看的是脉宽，不是占空比绝对值；"
          "不同品牌极限脉宽略有差异，所以要校准。")
    return [(pulse_to_angle(us)) for us in range(500, 2501, 50)]


# ============================================================
# 实验 3：TB6612 真值表
# ============================================================
def tb6612_truth():
    """返回 (IN1, IN2, PWM) -> 状态。"""
    table = [
        (0, 0, 0, "停止 / 短路刹车"),
        (1, 0, 1, "正转（OUT1 输出 PWM）"),
        (0, 1, 1, "反转（OUT2 输出 PWM）"),
        (1, 1, 1, "刹车（两输出同高）"),
        (1, 0, 0, "正转但 PWM=0 → 实际停止"),
        (0, 1, 0.5, "反转，半速"),
    ]
    return table


def exp_tb6612():
    print("=" * 68)
    print("实验 3  TB6612 真值表（IN1 / IN2 / PWM → 电机状态）")
    print("=" * 68)
    print(f"{'IN1':>5}{'IN2':>5}{'PWM':>6}   {'状态'}")
    print("-" * 68)
    table = tb6612_truth()
    for in1, in2, pwm, state in table:
        print(f"{in1:>5}{in2:>5}{str(pwm):>6}   {state}")
    print("-" * 68)
    print("要点：IN1/IN2 定方向，PWM 定速度；IN1=IN2 时刹车而非空转。STBY 必须拉高才工作。")
    return table


# ============================================================
# 实验 4：PWM 频率影响
# ============================================================
def exp_frequency():
    print("=" * 68)
    print("实验 4  PWM 频率的选择")
    print("=" * 68)
    print(f"{'频率':>8}{'周期':>10}{'适用性'}")
    print("-" * 68)
    rows = [
        (50, "20 ms", "舵机标准；直流电机会有明显抖动和噪音"),
        (500, "2 ms", "直流电机常用下限，噪音可接受"),
        (1000, "1 ms", "直流电机平滑，推荐"),
        (5000, "0.2 ms", "很平滑，但开关损耗上升"),
        (20000, "0.05 ms", "超声波段，无噪音，驱动需支持"),
    ]
    for f, period, note in rows:
        print(f"{f:>6}Hz{period:>10}   {note}")
    print("-" * 68)
    print("结论：舵机必须用 50Hz；直流电机用 1kHz 以上更平滑。ESP32 的 LEDC 可分别配置不同频率的通道。")
    return rows


# ============================================================
# 绘图
# ============================================================
def plot_all(rpm_rows, servo_angles, tb_rows, freq_rows):
    import os
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：占空比 vs 转速 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    ds = [r[0] for r in rpm_rows]
    rpms = [r[1] for r in rpm_rows]
    ax1.plot(ds, rpms, lw=2.5, color=BLUE)
    ax1.axvspan(0, DEADZONE, color=RED, alpha=0.12)
    ax1.text(DEADZONE / 2, 60, "死区\n不转", fontproperties=_FONT,
             ha="center", color=RED, fontsize=10)
    ax1.plot(0.5, motor_rpm(0.5), "o", color=ORANGE, ms=8)
    ax1.text(0.52, motor_rpm(0.5) + 6, f"50%→{motor_rpm(0.5):.0f}rpm",
             fontproperties=_FONT, color=ORANGE, fontsize=9)
    ax1.set_xlabel("PWM 占空比", fontproperties=_FONT)
    ax1.set_ylabel("稳态转速 rpm", fontproperties=_FONT)
    ax1.set_title("直流电机：占空比与转速（含死区）", fontproperties=_FONT)
    ax1.set_xticks(np.linspace(0, 1, 6))
    ax1.set_xticklabels([f"{int(x*100)}%" for x in np.linspace(0, 1, 6)], fontproperties=_FONT)

    # 舵机脉宽-角度
    us = np.linspace(500, 2500, 100)
    deg = [pulse_to_angle(u) for u in us]
    ax2.plot(us, deg, lw=2.5, color=GREEN)
    ax2.plot(1500, 90, "o", color=ORANGE, ms=9)
    ax2.text(1500, 84, "1500µs=90°中立", fontproperties=_FONT,
             ha="center", color=ORANGE, fontsize=9)
    ax2.axvline(500, color=PURPLE, ls="--", lw=1)
    ax2.axvline(2500, color=PURPLE, ls="--", lw=1)
    ax2.set_xlabel("脉宽 µs", fontproperties=_FONT)
    ax2.set_ylabel("角度 °", fontproperties=_FONT)
    ax2.set_title("舵机：脉宽与角度（50Hz）", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig03-01-pwm-rpm-and-servo.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：TB6612 真值表可视化 + PWM 波形 ----
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 4.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    ax.set_title("TB6612 方向逻辑（IN1/IN2 定方向）", fontproperties=_FONT)
    states = [("正转", "IN1=1 IN2=0", GREEN), ("反转", "IN1=0 IN2=1", BLUE),
              ("刹车", "IN1=1 IN2=1", RED), ("停止", "STBY=0", "#6b7280")]
    for i, (name, cond, c) in enumerate(states):
        y = 8.5 - i * 2.2
        ax.add_patch(FancyBboxPatch((0.5, y - 0.8), 8.5, 1.6,
                                    boxstyle="round,pad=0.1", fc=c, ec="none", alpha=0.85))
        ax.text(1, y, name, fontproperties=_FONT, color="white", fontsize=12,
                va="center", weight="bold")
        ax.text(4.5, y, cond, fontproperties=_FONT, color="white", fontsize=11, va="center")

    # PWM 波形示意
    t = np.linspace(0, 4, 500)
    for idx, (duty, col) in enumerate([(0.3, BLUE), (0.7, ORANGE)]):
        wave = (t % 1) < duty
        yoff = idx * 2.5
        ax2.step(t, wave + yoff, where="post", color=col, lw=2)
        ax2.text(4.05, 0.3 + yoff, f"{duty:.0%}", fontproperties=_FONT,
                 color=col, fontsize=10, va="center")
    ax2.set_xlim(0, 4.5)
    ax2.set_ylim(-0.2, 3.2)
    ax2.set_xlabel("时间", fontproperties=_FONT)
    ax2.set_yticks([])
    ax2.set_title("PWM：占空比=高电平占比", fontproperties=_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig03-02-tb6612-and-pwm-wave.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：PWM 频率与适用性 ----
    fig, ax = plt.subplots(figsize=(9, 4.2))
    freqs = [r[0] for r in freq_rows]
    periods = [0.020, 0.002, 0.001, 0.0002, 0.00005]
    ypos = range(len(freqs))
    ax.barh(list(ypos), periods, color=[PURPLE, BLUE, GREEN, ORANGE, RED])
    ax.set_yscale("log")
    ax2t = ax.twiny()
    ax2t.set_xlim(ax.get_xlim())
    ax.set_yticks(list(ypos))
    ax.set_yticklabels([f"{r[0]}Hz" for r in freq_rows], fontproperties=_FONT)
    ax.set_xlabel("周期（秒，对数轴）", fontproperties=_FONT)
    ax.set_title("PWM 频率：周期越短越平滑（舵机固定 50Hz）", fontproperties=_FONT)
    for i, (r, p) in enumerate(zip(freq_rows, periods)):
        ax.text(p, i, f"  {r[1]}", va="center", fontproperties=_FONT, fontsize=9)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig03-03-pwm-frequency.png", dpi=150)
    plt.close(fig)
    print("已生成 figs/fig03-01/02/03 三张图")


def main():
    rpm_rows = exp_pwm_rpm()
    print()
    servo_angles = exp_servo()
    print()
    tb_rows = exp_tb6612()
    print()
    freq_rows = exp_frequency()
    if "--plot" in sys.argv:
        print()
        plot_all(rpm_rows, servo_angles, tb_rows, freq_rows)


if __name__ == "__main__":
    main()
