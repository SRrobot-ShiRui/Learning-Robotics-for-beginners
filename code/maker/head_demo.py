#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 17 篇《头部：让视觉模块长在脖子上》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  二自由度云台：俯仰±45°、水平±90° 的视场覆盖与盲区
  实验 2  头部重心配重：配重前后舵机承受的静态力矩
  实验 3  表情矩阵电流：8×8 全亮 vs 眨眼 vs 圆形排布
  实验 4  头内走线：脖子转动时的线缆余量

只用 numpy / matplotlib。运行：
    python3 head_demo.py          # 打印全部数字
    python3 head_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import os
import math
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Arc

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

plt.rcParams["font.family"] = _FONT.get_name()
plt.rcParams["axes.unicode_minus"] = False
RED, BLUE, ORANGE, GREEN, GREY = "#C0392B", "#2E86AB", "#F18F01", "#3B8C3B", "#888888"

FIGDIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "figs")


# ============ 实验 1：云台视场覆盖 ============
def exp1():
    print("=" * 70)
    print("实验 1  二自由度云台视场覆盖（俯仰±45° / 水平±90°）")
    print("-" * 70)
    pan_range = 90          # 水平±90°
    tilt_range = 45         # 俯仰±45°
    hfov, vfov = 60, 45     # OV2640 典型视场角
    h_cover = 2 * pan_range + hfov
    v_cover = 2 * tilt_range + vfov
    body_block = 60         # 机身遮挡约 60°
    net = h_cover - body_block
    print(f"水平：舵机±{pan_range}° + 镜头{hfov}° = 理论覆盖 {h_cover}°")
    print(f"      扣机身遮挡 {body_block}° → 实际可用 {net}°")
    print(f"俯仰：舵机±{tilt_range}° + 镜头{vfov}° = 垂直覆盖 {v_cover}°")
    # 摄像头安装高 12cm，低头极限能看多近的地面
    cam_h = 12.0
    down_limit = tilt_range + vfov / 2       # 视场下边缘俯角 67.5°
    up_limit = tilt_range - vfov / 2         # 视场上边缘俯角 22.5°
    d_near = cam_h / math.tan(math.radians(down_limit))
    d_far = cam_h / math.tan(math.radians(up_limit))
    print(f"低头极限：视场下边缘俯角 {down_limit:.1f}° → 最近可见地面 {d_near:.1f}cm")
    print(f"          视场上边缘俯角 {up_limit:.1f}° → 最远可见地面 {d_far:.1f}cm")
    # 想看自己的脚尖（前方 10cm）需要多大俯角
    foot_need = math.degrees(math.atan(cam_h / 10.0))
    print(f"看脚尖（前方10cm）：需要俯角 {foot_need:.1f}° > 舵机上限 {tilt_range}° → 看不到")
    print("要点：水平±90° 转身加镜头视场，理论覆盖 240°；低头看近处、抬头看远处靠俯仰轴。")
    return dict(pan=pan_range, tilt=tilt_range, hfov=hfov, vfov=vfov,
                h_cover=h_cover, net=net, v_cover=v_cover,
                d_near=d_near, d_far=d_far, foot_need=foot_need)


# ============ 实验 2：重心配重 ============
def exp2():
    print("=" * 70)
    print("实验 2  头部重心配重：舵机承受的静态力矩")
    print("-" * 70)
    # (名称, 质量g, 距俯仰轴前方的距离cm)
    parts = [("外壳", 80, 3.0), ("摄像头+云台架", 60, 2.0), ("表情板", 20, 1.0)]
    moment = sum(m * d for _, m, d in parts)
    total_mass = sum(m for _, m, d in parts)
    print(f"头部总质量 {total_mass}g，前倾力矩 Σ(m×d) = {moment:.0f} g·cm")
    # 后配重 @2cm
    back_arm = 2.0
    need = moment / back_arm
    print(f"若用 {back_arm}cm 后的配重块平衡：需要 {need:.0f}g（比整个头还重，不现实）")
    # 优化布局后
    parts2 = [("外壳", 60, 2.0), ("摄像头+云台架", 60, 1.0), ("表情板", 20, 1.0)]
    moment2 = sum(m * d for _, m, d in parts2)
    need2 = moment2 / back_arm
    print(f"优化布局（摄像头后移、外壳减重）后：力矩 {moment2:.0f} g·cm")
    print(f"      配重块降至 {need2:.0f}g（可行）")
    # MG90S 扭矩
    torque_gfcm = 2500   # 2.5 kgf·cm @4.8V
    print(f"MG90S 堵转扭矩 {torque_gfcm} g·cm，静态力矩占比 {moment/torque_gfcm*100:.0f}%")
    print("要点：静态力矩不超限，但长期保持会让齿轮持续受力→扫齿。配重把力矩压到接近零，")
    print("      齿轮只承担动态惯性，这才是金属齿轮+配重的真正意义。")
    return dict(moment=moment, moment2=moment2, need=need, need2=need2,
                total_mass=total_mass, torque=torque_gfcm,
                parts=parts, parts2=parts2)


# ============ 实验 3：表情矩阵电流 ============
def exp3():
    print("=" * 70)
    print("实验 3  表情矩阵电流（WS2812B 每颗全白 60mA）")
    print("-" * 70)
    per_led = 60  # mA
    grid = 8
    n_all = grid * grid
    i_all = n_all * per_led
    print(f"8×8 = {n_all} 颗，全白全亮：{i_all}mA = {i_all/1000:.2f}A")
    # 眨眼：两只眼各 8 颗 = 16 颗
    n_eyes = 16
    i_eyes = n_eyes * per_led
    print(f"眨眼（两眼各8颗={n_eyes}颗）全亮：{i_eyes}mA = {i_eyes/1000:.2f}A")
    dim = 0.30
    print(f"亮度降到 {int(dim*100)}%：{i_eyes*dim:.0f}mA")
    # 圆形排布
    r_grid = 3.5
    n_circle = int(math.pi * r_grid ** 2)
    saving = (1 - n_circle / n_all) * 100
    print(f"圆形排布（半径{r_grid}格）约 {n_circle} 颗，比方形{n_all}颗省 {saving:.0f}%")
    print("要点：64颗全亮 3.84A，独立 5V/4A 供电；眼睛只亮16颗、亮度30%，电流降到 0.29A。")
    return dict(per_led=per_led, n_all=n_all, i_all=i_all, n_eyes=n_eyes,
                i_eyes=i_eyes, dim=dim, i_dim=i_eyes*dim,
                n_circle=n_circle, saving=saving)


# ============ 实验 4：走线余量 ============
def exp4():
    print("=" * 70)
    print("实验 4  头内走线：螺旋套管的余量")
    print("-" * 70)
    neck_r = 1.5        # 脖子半径 cm
    pan = 90            # 单侧转角
    arc = neck_r * math.radians(2 * pan)   # 转 180° 的弧长
    margin = 0.20
    need = arc * (1 + margin)
    stretch = 0.30
    tube = 6.0
    real_margin = (tube / arc - 1) * 100
    print(f"脖子半径 {neck_r}cm，水平转 ±{pan}°（共180°）→ 线缆扫过弧长 {arc:.2f}cm")
    print(f"留 {int(margin*100)}% 余量 → 活动段至少 {need:.2f}cm")
    print(f"螺旋套管可拉伸约 {int(stretch*100)}%，选 {tube}cm 活动段 → 实际余量 {real_margin:.0f}%")
    print("要点：不留余量，转到极限时线缆绷直、根部脱焊；螺旋管+20%余量是转头不扯线的关键。")
    return dict(neck_r=neck_r, arc=arc, need=need, tube=tube,
                real_margin=real_margin)


# ============ 绘图 ============
def plot_all(e1, e2, e3, e4):
    os.makedirs(FIGDIR, exist_ok=True)

    # ---- 图 1：云台结构与视场覆盖 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 5))
    # 左：云台结构示意
    ax1.add_patch(FancyBboxPatch((-1.2, -0.9), 2.4, 1.8, boxstyle="round,pad=0.15,rounding_size=0.25",
                                 fc="#EAF4FB", ec=BLUE, lw=2))
    ax1.text(0, 0.35, "头部外壳", ha="center", fontproperties=_FONT, fontsize=11, color=BLUE)
    ax1.text(0, -0.15, "OV2640+表情板", ha="center", fontproperties=_FONT, fontsize=9)
    ax1.add_patch(FancyBboxPatch((-0.35, -1.9), 0.7, 0.9, boxstyle="round,pad=0.08",
                                 fc="#FFF3E0", ec=ORANGE, lw=2))
    ax1.text(0, -1.45, "俯仰舵机\nch5", ha="center", va="center", fontproperties=_FONT, fontsize=8.5)
    ax1.add_patch(FancyBboxPatch((-0.4, -2.9), 0.8, 0.8, boxstyle="round,pad=0.08",
                                 fc="#E8F5E9", ec=GREEN, lw=2))
    ax1.text(0, -2.5, "水平舵机\nch6", ha="center", va="center", fontproperties=_FONT, fontsize=8.5)
    ax1.annotate("俯仰轴 ±45°", xy=(0.9, -1.5), xytext=(1.5, -1.1),
                 arrowprops=dict(arrowstyle="->", color=RED, lw=1.8),
                 fontproperties=_FONT, fontsize=9, color=RED)
    ax1.annotate("水平轴 ±90°", xy=(0.6, -2.6), xytext=(1.4, -2.9),
                 arrowprops=dict(arrowstyle="->", color=RED, lw=1.8),
                 fontproperties=_FONT, fontsize=9, color=RED)
    ax1.text(0, -3.5, "MG90S 金属齿轮（防扫齿）", ha="center", fontproperties=_FONT,
             fontsize=9.5, color=GREY)
    ax1.set_xlim(-2.3, 3.2); ax1.set_ylim(-3.9, 1.4)
    ax1.set_aspect("equal"); ax1.axis("off")
    ax1.set_title("二自由度云台结构", fontproperties=_FONT, fontsize=12)
    # 右：水平视场覆盖（极坐标）
    ax2.remove()
    ax2 = fig.add_subplot(1, 2, 2, projection="polar")
    half = e1["h_cover"] / 2
    theta = np.linspace(math.radians(-half), math.radians(half), 100)
    ax2.fill_between(theta, 0, 1, color=BLUE, alpha=0.25)
    ax2.plot(theta, np.ones_like(theta), color=BLUE, lw=2)
    ax2.set_theta_zero_location("N")
    ax2.set_theta_direction(-1)
    ax2.set_thetagrids([0, 90, 180, 270], labels=["前", "右", "后", "左"],
                       fontproperties=_FONT)
    ax2.set_yticks([])
    ax2.set_title("水平视场覆盖", fontproperties=_FONT, fontsize=12, pad=16)
    fig.text(0.76, 0.02, f"理论覆盖 {e1['h_cover']}°，扣机身遮挡后净可用 {e1['net']}°",
             ha="center", fontproperties=_FONT, fontsize=9.5, color=RED)
    fig.tight_layout(rect=[0, 0.06, 1, 1])
    fig.savefig(f"{FIGDIR}/fig17-01-gimbal-and-fov.png", dpi=150)
    plt.close(fig)

    # ---- 图 2：重心配重 + 表情电流 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    labels = ["配重前", "优化布局", "加配重后"]
    vals = [e2["moment"], e2["moment2"], 20]
    bars = ax1.bar(labels, vals, color=[RED, ORANGE, GREEN])
    for b, v in zip(bars, vals):
        ax1.text(b.get_x() + b.get_width()/2, v + 12, f"{v:.0f}", ha="center",
                 fontproperties=_FONT, fontsize=10)
    ax1.set_ylabel("静态力矩 (g·cm)", fontproperties=_FONT)
    ax1.set_title("头部重心配重效果", fontproperties=_FONT)
    ax1.set_ylim(0, max(vals)*1.25)
    ax1.text(0.5, 0.92, f"MG90S 堵转 {e2['torque']} g·cm", transform=ax1.transAxes,
             ha="center", fontproperties=_FONT, fontsize=9, color=GREY)
    for lab in ax1.get_xticklabels():
        lab.set_fontproperties(_FONT)
    # 电流对比
    labs2 = ["全亮64颗", "眨眼16颗", "眨眼@30%", "圆形38颗@30%"]
    vals2 = [e3["i_all"], e3["i_eyes"], e3["i_dim"], e3["n_circle"]*e3["per_led"]*e3["dim"]]
    bars2 = ax2.bar(labs2, vals2, color=[RED, ORANGE, BLUE, GREEN])
    for b, v in zip(bars2, vals2):
        ax2.text(b.get_x() + b.get_width()/2, v + 90, f"{v:.0f}", ha="center",
                 fontproperties=_FONT, fontsize=9)
    ax2.set_ylabel("电流 (mA)", fontproperties=_FONT)
    ax2.set_title("表情电流：全亮/眨眼/调光/圆形", fontproperties=_FONT)
    ax2.set_ylim(0, max(vals2)*1.25)
    for lab in ax2.get_xticklabels():
        lab.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig17-02-balance-and-led.png", dpi=150)
    plt.close(fig)

    # ---- 图 3：走线余量 + 低头视场 ----
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8))
    # 左：走线余量
    ax1.add_patch(Arc((0, 0), 3, 3, theta1=0, theta2=360, color=GREY, lw=2, ls="--"))
    ax1.plot(0, 0, "o", color=RED, ms=12)
    ax1.text(0, 0.25, "脖子轴", ha="center", fontproperties=_FONT, fontsize=10)
    t = np.linspace(0, 2*math.pi, 200)
    ax1.plot(1.5*np.cos(t), 1.5*np.sin(t), color=BLUE, lw=2.5)
    ax1.annotate(f"扫过弧长 {e4['arc']:.2f}cm", xy=(1.5, 0), xytext=(2.2, 1.3),
                 arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.6),
                 fontproperties=_FONT, fontsize=9.5, color=BLUE)
    ax1.text(0, -2.1, f"活动段 {e4['tube']}cm（余量 {e4['real_margin']:.0f}%）",
             ha="center", fontproperties=_FONT, fontsize=10.5, color=GREEN)
    ax1.set_xlim(-2.6, 3.6); ax1.set_ylim(-2.5, 2.2)
    ax1.set_aspect("equal"); ax1.axis("off")
    ax1.set_title("螺旋套管走线余量", fontproperties=_FONT, fontsize=12)
    # 右：俯仰看地面范围
    angles = np.linspace(-45, 45, 200)
    # 视场下边缘俯角 = 云台俯角 + 半视场；≤3° 时视线近乎水平，看不到地面（距离→∞，绘图截到 60cm）
    def near_ground(a):
        edge = a + e1["vfov"] / 2
        if edge <= 3:
            return 60.0
        return min(12 / math.tan(math.radians(edge)), 60.0)
    d_near_list = [near_ground(a) for a in angles]
    ax2.plot(angles, d_near_list, color=BLUE, lw=2.5)
    ax2.axhline(e1["d_near"], color=GREEN, ls="--", lw=1.5)
    ax2.text(0.5, 0.62, f"低头-45°→最近 {e1['d_near']:.1f}cm", transform=ax2.transAxes,
             ha="center", fontproperties=_FONT, fontsize=9.5, color=GREEN)
    ax2.text(0.5, 0.92, f"看脚尖需 {e1['foot_need']:.1f}°（超出±45°）", transform=ax2.transAxes,
             ha="center", fontproperties=_FONT, fontsize=9.5, color=RED)
    ax2.set_xlabel("俯仰角 (°)", fontproperties=_FONT)
    ax2.set_ylabel("最近可见地面距离 (cm)", fontproperties=_FONT)
    ax2.set_ylim(0, 65)
    ax2.set_title("俯仰轴决定的可见范围", fontproperties=_FONT)
    for lab in ax2.get_xticklabels() + ax2.get_yticklabels():
        lab.set_fontproperties(_FONT)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig17-03-wiring-and-pitch.png", dpi=150)
    plt.close(fig)

    print("已生成 3 张配图于:", os.path.abspath(FIGDIR))


def main():
    e1 = exp1()
    e2 = exp2()
    e3 = exp3()
    e4 = exp4()
    if "--plot" in sys.argv:
        plot_all(e1, e2, e3, e4)


if __name__ == "__main__":
    main()
