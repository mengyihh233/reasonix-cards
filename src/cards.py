# -*- coding: utf-8 -*-
"""reasonix-cards：用 matplotlib + Pillow 生成可视化学习卡片 PNG。

当前卡片主题：泰勒级数入门（Taylor series — introduction）。
每个卡片 = 一张自包含 PNG，Reasonix 桌面端通过 MCP image content 内嵌渲染。
"""
from __future__ import annotations

import base64
import io
import math

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager


# ---------- 中文字体 ----------
_CJK_CANDIDATES = ["Microsoft YaHei", "SimHei", "Noto Sans SC", "DengXian",
                   "SimSun", "WenQuanYi Zen Hei", "PingFang SC"]


def _resolve_cjk_font() -> str:
    """返回系统首个可用的中文字体名，找不到则 None（英文系统兜底）。"""
    available = {f.name for f in font_manager.fontManager.ttflist}
    for name in _CJK_CANDIDATES:
        if name in available:
            return name
    return None


_FONT = _resolve_cjk_font()


def _cfg(font_family, size):
    return {"fontsize": size, "family": font_family}


# ---------- 图表：泰勒逼近 ----------
def _taylor_panel(fig, ax, font):
    """画 sin(x) 及其各阶麦克劳林多项式逼近，直观表达"泰勒在干什么"。

    sin x 的麦克劳林展开：
        sin x ≈ x - x^3/3! + x^5/5! - x^7/7! + ...
    阶数越高，多项式越靠近原函数（离 0 点越远处也越贴合）。
    """
    x = np.linspace(-3.2, 3.2, 400)
    ax.plot(x, np.sin(x), "k-", linewidth=2.4, label="sin(x) 原函数", zorder=5)

    palette = ["#4C9BE8", "#4CB782", "#F2A541", "#D9604F"]
    orders = [(1, 0), (3, 1), (5, 2), (7, 3)]  # (多项式最高次, 颜色索引)
    for deg, ci in orders:
        coeff = [0.0] * (deg + 1)
        for k in range(0, deg + 1, 2):  # sin x 只有奇次项
            sign = 1 if (k // 2) % 2 == 0 else -1
            coeff[k] = sign / math.factorial(k) if k > 0 else 0.0
        y = np.polynomial.polynomial.polyval(x, coeff)
        ax.plot(x, y, color=palette[ci], linewidth=1.6,
                label=f"{deg} 次逼近", zorder=4, alpha=0.9)

    ax.axhline(0, color="gray", linewidth=0.8, zorder=1)
    ax.axvline(0, color="gray", linewidth=0.8, zorder=1)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(True, axis="y", alpha=0.3)
    ax.set_xlim(-3.4, 3.4)
    ax.set_ylim(-1.9, 1.9)
    ax.set_xlabel("x", fontproperties=font, fontsize=12)
    ax.set_ylabel("y", fontproperties=font, fontsize=12)
    ax.set_title("sin(x) 与其麦克劳林多项式逼近",
                 fontproperties=font, fontsize=14, pad=12)
    ax.legend(fontsize=10, prop=font, loc="lower left")


# ---------- 主卡片 ----------
def render_taylor_intro_card() -> bytes:
    """渲染「泰勒级数是什么（入门）」卡片，返回 PNG 字节。"""
    font = font_manager.FontProperties(family=_FONT) if _FONT else None
    if font is None:
        font = font_manager.FontProperties()

    fig = plt.figure(figsize=(11, 8), facecolor="#fafaf7")
    fig.subplots_adjust(top=0.74, bottom=0.10, left=0.09, right=0.96)

    ax = fig.add_subplot(111)
    _taylor_panel(fig, ax, font)

    # 顶部：标题 + 一句话 + 公式（用 mathtext，天然支持 LaTeX 数学）
    fig.text(0.09, 0.92, "泰勒级数是什么（入门）", fontproperties=font, fontsize=22, weight="bold", color="#1f2937")
    fig.text(0.09, 0.86,
             "泰勒级数把一个复杂的函数，表示成关于某一点的无穷多项式之和。\n"
             "越往高阶加项，这个多项式就越是“复制”原函数（在某点附近）。",
             fontproperties=font, fontsize=13, color="#374151")

    # 通用公式： f(x) = Σ f⁽ⁿ⁾(a)/n! · (x−a)ⁿ  （mathtext 语法）
    fig.text(0.09, 0.775,
             r"$f(x)=\sum_{n=0}^{\infty}\frac{f^{(n)}(a)}{n!}\,(x-a)^{n}$",
             fontsize=22, color="#7C3AED")

    fig.text(0.09, 0.15,
             "看上方图：灰色的 sin(x) 是原函数，彩色线是它的多项式逼近。\n"
             "展开点 a=0（叫麦克劳林级数）：阶数越高，多项式在更大范围内贴合原曲线。",
             fontproperties=font, fontsize=12, color="#374151")

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    plt.close(fig)
    return buf.getvalue()


# ---------- 工具入口 ----------
# 渲染结果默认输出目录（保证图片有稳定路径可打开）
import os

DEFAULT_OUTPUT_DIR = os.environ.get(
    "REASONIX_CARDS_OUTPUT_DIR",
    "D:/学习区/.reasonix-cards-out",
).rstrip("/\\")


def _resolve_output_path(out_path: str | None, default_ext: str = ".png") -> str:
    if out_path and os.path.isabs(out_path):
        return out_path
    safe = (out_path or "").strip()
    name = safe if safe else "card"
    if os.path.splitext(name)[1] not in (".png", ".jpg", ".jpeg", ".gif"):
        name += default_ext
    return os.path.join(DEFAULT_OUTPUT_DIR, name)


def render_card(args: dict) -> bytes:
    """根据工具参数渲染相应卡片 PNG。当前实现「泰勒级数入门」。

    未来可扩展：topic 参数 -> 不同主题的渲染函数。
    """
    topic = str(args.get("topic", "taylor-intro") or "taylor-intro")
    if topic == "taylor-intro":
        return render_taylor_intro_card()
    # 未知主题回退到入门卡片
    return render_taylor_intro_card()


def render_card_to_file(args: dict) -> str:
    """渲染卡片 PNG 并写入磁盘，返回绝对路径。"""
    png = render_card(args)
    out_path = _resolve_output_path(args.get("output_file"))
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "wb") as fh:
        fh.write(png)
    return out_path


def file_uri(path: str) -> str:
    """把本地路径转成 file URI（正斜杠 + 适当编码）。"""
    import pathlib
    p = pathlib.Path(path).resolve()
    return "file:///" + p.as_posix()


def markdown_image(path: str, alt_text: str = "学习卡片") -> str:
    """生成本地图片的 markdown 引用。"""
    return f"![{alt_text}]({file_uri(path)})"


def png_to_image_content(png_bytes: bytes) -> dict:
    """把 PNG 字节转成 MCP image content。"""
    b64 = base64.b64encode(png_bytes).decode("ascii")
    return {"type": "image", "data": b64, "mimeType": "image/png"}
