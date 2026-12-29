#!/usr/bin/env python3
"""システム全体の図（docs/images/system_flow.png）を作る。

使い方: python3 analysis/make_system_figure.py （matplotlib と日本語フォント Hiragino が必要）
公開リポジトリに載せる図なので、設置場所・IPアドレス・認証情報は書かない。
"""
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUTPUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "images" / "system_flow.png"
plt.rcParams["font.family"] = "Hiragino Sans"


def box(ax, x, y, w, h, title, body=""):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.2",
                                fc="#ffffff", ec="#555555", lw=1.4))
    cy = y + h / 2
    ax.text(x + w / 2, cy + (h / 2 - 3.3 if body else 0), title,
            ha="center", va="center", fontsize=13, fontweight="bold")
    if body:
        ax.text(x + w / 2, cy - 2.6, body, ha="center", va="center", fontsize=10.5,
                linespacing=1.5)


def area(ax, x, y, w, h, title, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5",
                                fc=color, ec="none"))
    ax.text(x + 1.5, y + h - 2.5, title, fontsize=12, color="#333333", va="center")


def arrow(ax, start, end, label="", offset=(0, 1.8), dashed=False):
    ax.annotate("", xy=end, xytext=start,
                arrowprops=dict(arrowstyle="-|>", lw=1.8, color="#333333", mutation_scale=18,
                                linestyle="--" if dashed else "-"))
    if label:
        ax.text((start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1],
                label, ha="center", va="center", fontsize=10.5)


def main():
    fig, ax = plt.subplots(figsize=(14, 8), dpi=130)
    ax.set_xlim(0, 140)
    ax.set_ylim(0, 80)
    ax.axis("off")
    fig.subplots_adjust(0, 0, 1, 1)

    area(ax, 1, 3, 78, 74, "屋内の観測", "#eef5ff")
    area(ax, 51, 20, 26, 52, "Raspberry Pi Model B", "#fde9ee")
    area(ax, 89, 29, 27, 38, "GitHub（public）", "#eeeeee")
    area(ax, 89, 3, 50, 23, "", "#fff4e0")
    ax.text(90.5, 5.3, "見守りと通知", fontsize=12, color="#333333", va="center")

    box(ax, 3, 46, 16, 16, "ENV III", "気温・湿度\n気圧")
    box(ax, 28, 46, 17, 16, "M5Stack\nCoreS3")
    box(ax, 28, 25, 17, 13, "SDカード", "1分ごとに\nCSV保存")
    box(ax, 28, 7, 17, 12, "スマホ", "Bluefy で受信\n（手動）")

    box(ax, 53, 46, 22, 18, "取り込みと公開", "auto_publish.py\n毎時7分（cron）")
    box(ax, 53, 23, 22, 14, "監視", "電池低下・\n連続失敗・生存合図")

    box(ax, 91, 46, 23, 15, "リポジトリ", "web/data/\nグラフ用データ")
    box(ax, 91, 31, 23, 11, "GitHub Pages", "web/graph.html")
    box(ax, 123, 31, 15, 11, "スマホ\nPC")
    box(ax, 123, 66, 15, 12, "気象庁", "アメダス\n（比較用）")

    box(ax, 91, 8, 23, 12, "healthchecks.io", "合図が途絶えたら\n停止と判断")
    box(ax, 125, 8, 12, 12, "Slack")

    arrow(ax, (19, 54), (28, 54), "I2C")
    arrow(ax, (36.5, 46), (36.5, 38), "保存", (3.2, 0))
    arrow(ax, (45, 55), (53, 55), "BLE")
    ax.plot([28, 23, 23], [49, 49, 13], color="#333333", lw=1.8, ls="--")
    arrow(ax, (23, 13), (28, 13))
    ax.text(20.5, 31, "BLE", ha="center", fontsize=10.5)
    arrow(ax, (64, 46), (64, 37))
    arrow(ax, (75, 54), (91, 54), "git push")
    arrow(ax, (123, 72), (70, 64), "観測値を取得", (0, 2.6))
    arrow(ax, (102.5, 46), (102.5, 42), "公開", (3.5, 0))
    arrow(ax, (123, 36.5), (114, 36.5), "閲覧", (0, 2))
    arrow(ax, (75, 27), (91, 15), "生存合図", (-2.5, -2))
    arrow(ax, (114, 14), (125, 14), "停止を通知", (0, 2.2))
    arrow(ax, (75, 34), (127, 20), "電池低下・連続失敗を通知", (-4, 2.6))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT)


if __name__ == "__main__":
    main()
