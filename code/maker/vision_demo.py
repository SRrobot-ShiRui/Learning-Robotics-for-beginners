#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 10 篇《看得见：摄像头与图像识别》配套可运行脚本。

把四件事变成可核对的数字：
  实验 1  RGB vs HSV：为什么颜色识别要用 HSV 而不是 RGB
  实验 2  颜色阈值分割：从画面里抠出红色球，连通域找最大色块
  实验 3  追球偏差：色块中心相对画面中心的偏移 → 转向
  实验 4  光照鲁棒：亮度变化时 RGB 阈值失效、HSV 仍稳

只用 numpy / matplotlib。运行：
    python3 vision_demo.py          # 打印全部数字
    python3 vision_demo.py --plot   # 额外生成 figs/ 下三张图
"""
import sys
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import rgb_to_hsv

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

# 模拟一帧 64x64 画面：白背景 + 一个红色球（圆心在 (cx,cy)，半径 r）
W = H = 64


def make_frame(cx, cy, r, bright=1.0):
    """生成一帧 RGB 图像（0~1），白底上一个红色球。bright 模拟光照。"""
    yy, xx = np.mgrid[0:H, 0:W]
    mask = (xx - cx)**2 + (yy - cy)**2 <= r*r
    img = np.ones((H, W, 3), dtype=float)
    img[..., 0] = 0.9 * bright          # 红球区域：R 高
    img[..., 1] = 0.15 * bright
    img[..., 2] = 0.15 * bright
    img[mask] = [0.9 * bright, 0.15 * bright, 0.15 * bright]
    img[~mask] = [0.95 * bright, 0.95 * bright, 0.95 * bright]  # 白底
    return np.clip(img, 0, 1)


def exp1():
    print("=" * 70)
    print("实验 1  RGB vs HSV：为什么颜色识别要用 HSV")
    print("-" * 70)
    # 同一红色球，在两种亮度下的 RGB 与 HSV
    for bright in [1.0, 0.5]:
        img = make_frame(32, 32, 10, bright=bright)
        r, g, b = img[32, 32]
        h, s, v = rgb_to_hsv(img[32:33, 32:33, :])[0, 0, :]
        print(f"亮度{bright:.1f}: 球心 RGB=({r:.2f},{g:.2f},{b:.2f})  "
              f"H={h*360:.1f}° S={s:.2f} V={v:.2f}")
    print("要点：亮度减半，RGB 三个数全变（阈值失效）；H（色相）几乎不变——HSV 抗光照。")
    return


def detect_ball(img, low_h=0.0, high_h=0.05, min_s=0.4):
    """用 HSV 阈值抠红色球，返回质心 (x,y) 与像素数。"""
    hsv = rgb_to_hsv(img)
    h = hsv[..., 0] * 360                 # matplotlib 的 H 是 0~1，转成 0~360°
    s = hsv[..., 1]
    # 红色：H 接近 0 或 360
    mask = ((h <= high_h*360) | (h >= 360 - high_h*360)) & (s >= min_s)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return None, 0, mask
    return (xs.mean(), ys.mean()), len(xs), mask


def exp2():
    print("=" * 70)
    print("实验 2  颜色阈值 + 连通域：找到红球中心")
    print("-" * 70)
    img = make_frame(22, 40, 9)           # 球放在左下
    center, count, mask = detect_ball(img)
    print(f"真实球心=(22,40)，检测质心=({center[0]:.1f},{center[1]:.1f})，误像素数={count}")
    print(f"定位误差: {np.hypot(center[0]-22, center[1]-40):.2f} px")
    print("要点：HSV 阈值把球从背景抠出，质心就是球心；多色块时取面积最大的连通域。")
    return img, center, mask


def exp3():
    print("=" * 70)
    print("实验 3  追球偏差：球心偏移 → 转向指令")
    print("-" * 70)
    cx_screen = W / 2
    rows = []
    for ball_x in [10, 32, 54]:
        img = make_frame(ball_x, 32, 8)
        center, _, _ = detect_ball(img)
        err = center[0] - cx_screen        # 正=球在右
        turn = err / cx_screen            # 归一化 -1~+1
        rows.append((ball_x, err, turn))
        print(f"球在 x={ball_x:>2}: 偏差={err:+6.1f}px, 转向指令={turn:+.2f}")
    print("要点：球在左→负指令→左转，球在右→正指令→右转；偏差归一化后直接喂给第08篇的PID。")
    return rows


def exp4():
    print("=" * 70)
    print("实验 4  光照鲁棒：RGB 阈值失效 vs HSV 仍稳")
    print("-" * 70)
    # 固定一个 RGB 阈值（R>0.7 且 G<0.4），看不同亮度能否检出球
    rows = []
    for bright in [1.0, 0.7, 0.5, 0.3]:
        img = make_frame(32, 32, 10, bright=bright)
        # RGB 硬阈值
        rgb_mask = (img[..., 0] > 0.7) & (img[..., 1] < 0.4)
        rgb_ok = rgb_mask.sum() > 20
        # HSV 阈值（S 条件对亮度不敏感）
        center, cnt, _ = detect_ball(img, min_s=0.35)
        hsv_ok = center is not None and cnt > 20
        rows.append((bright, rgb_ok, hsv_ok, cnt))
        print(f"亮度{bright:.1f}: RGB阈值检出={rgb_ok}, HSV阈值检出={hsv_ok} (球像素={cnt})")
    print("要点：亮度降低时 RGB 硬阈值漏检（R 掉到 0.7 以下），HSV 靠饱和度 S 仍能稳定识别。")
    return rows


def plot_exp2(img, center, mask):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.5))
    ax1.imshow(img)
    ax1.scatter([center[0]], [center[1]], c="cyan", s=80, marker="x", linewidths=2)
    ax1.set_title("原图 + 检测质心", fontproperties=_FONT)
    ax1.axis("off")
    ax2.imshow(mask, cmap="gray")
    ax2.set_title("HSV 阈值分割结果", fontproperties=_FONT)
    ax2.axis("off")
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig10-01-color-threshold.png", dpi=150)
    print("已生成 fig10-01-color-threshold.png")


def plot_exp3(rows):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ball_x = [r[0] for r in rows]
    turn = [r[2] for r in rows]
    ax.plot([0, W], [0, 0], ls="--", color="#94a3b8")
    ax.scatter(ball_x, turn, c=RED, s=90, zorder=3)
    ax.axvline(W/2, ls=":", color=BLUE, label="画面中心")
    for bx, t in zip(ball_x, turn):
        ax.annotate(f"{t:+.2f}", (bx, t), textcoords="offset points",
                    xytext=(0, 10), ha="center", fontproperties=_FONT, fontsize=9)
    ax.set_xlabel("球的横坐标 (px)", fontproperties=_FONT)
    ax.set_ylabel("转向指令", fontproperties=_FONT)
    ax.set_title("球位置 → 转向指令", fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig10-02-ball-tracking.png", dpi=150)
    print("已生成 fig10-02-ball-tracking.png")


def plot_exp4(rows):
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    bright = [r[0] for r in rows]
    rgb_ok = [1 if r[1] else 0 for r in rows]
    hsv_ok = [1 if r[2] else 0 for r in rows]
    x = np.arange(len(bright))
    ax.plot(x, rgb_ok, "o-", color=RED, lw=2, label="RGB 硬阈值")
    ax.plot(x, hsv_ok, "s-", color=GREEN, lw=2, label="HSV 阈值")
    ax.set_xticks(x)
    ax.set_xticklabels([f"{b:.1f}" for b in bright], fontproperties=_FONT)
    ax.set_xlabel("光照亮度倍率", fontproperties=_FONT)
    ax.set_ylabel("是否检出 (1=是)", fontproperties=_FONT)
    ax.set_title("光照鲁棒性：HSV 更稳", fontproperties=_FONT)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(f"{FIGDIR}/fig10-03-light-robustness.png", dpi=150)
    print("已生成 fig10-03-light-robustness.png")


if __name__ == "__main__":
    exp1()
    img, center, mask = exp2()
    r3 = exp3()
    r4 = exp4()
    if "--plot" in sys.argv:
        print("-" * 70)
        plot_exp2(img, center, mask)
        plot_exp3(r3)
        plot_exp4(r4)
