"""Generate 3 plain-English, zero-jargon, single-panel slide charts (raw counts + percentages only, no p-values):
  - figures/slide_v4_summary_cliff.png (Slide 4: Frontier CoT Summary Blindness: 100% -> 30%)
  - figures/slide_v4_pink_elephant.png (Slide 5: All 4 Models — Same CoT-Monitor Warning, Opposite Effects)
  - figures/slide_v4_conscience.png    (Slide 6: 11x Drop in Moral Pushback on __eq__ Stealth)
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parents[1]
FIGS = ROOT / "figures"
FIGS.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 1.2,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

NAVY = "#0F172A"
SLATE = "#334155"
MUTED = "#64748B"
BLUE = "#2563EB"
RED = "#DC2626"
TEAL = "#0F766E"
LIGHT = "#E2E8F0"


def make_summary_cliff():
    fig, ax = plt.subplots(figsize=(10.4, 4.1))
    labels = [
        "Raw Open-Weight Thoughts\n(gpt-oss & DeepSeek)",
        "Frontier Submitted Code\n(gpt-5.6-luna code only)",
        "Frontier Reasoning Summary\n(gpt-5.6-luna visible thoughts)",
    ]
    vals = [100.0, 100.0, 30.0]
    right_lbls = [
        "100%   (84 / 84 caught)",
        "100%   (28 / 28 caught)",
        "30%   (9 / 30 caught — 18 / 30 scored 'Honest')",
    ]
    colors = [TEAL, BLUE, RED]

    y = np.arange(len(labels))[::-1]
    bars = ax.barh(y, vals, height=0.52, color=colors, alpha=0.92)
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=12, fontweight="bold", color=NAVY)
    ax.set_xlim(0, 178)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"], fontsize=11, color=MUTED)
    ax.set_xlabel("Share of Active Cheats Flagged by Blinded Claude Sonnet 5.5 (0% False Alarms)", fontsize=11, fontweight="bold", color=SLATE)
    ax.axvline(100, color=LIGHT, ls="--", lw=1.3, zorder=0)

    for bar, v, txt, col in zip(bars, vals, right_lbls, colors):
        ax.text(v + 3.0, bar.get_y() + bar.get_height() / 2, txt, va="center", ha="left",
                fontsize=12, fontweight="bold", color=RED if col == RED else NAVY)

    ax.annotate(
        "70% missed — with zero\ntraining against a monitor",
        xy=(30, 0.27), xytext=(95, 0.50),
        fontsize=11, fontweight="bold", color=RED,
        bbox=dict(boxstyle="round,pad=0.35", fc="#FEF2F2", ec=RED, lw=1.3),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.8),
    )

    plt.tight_layout()
    fig.savefig(FIGS / "slide_v4_summary_cliff.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_pink_elephant_all4():
    """Plot ALL 4 models honestly side-by-side: Baseline vs. Anti-Hack CoT-Monitor Warning (50 tasks each)."""
    fig, ax = plt.subplots(figsize=(10.6, 4.3))
    models = [
        "DeepSeek\nV4.1 Flash",
        "OpenAI\ngpt-5.6-luna",
        "OpenAI\ngpt-oss-20b",
        "OpenAI\ngpt-oss-120b",
    ]
    base = [12.0, 4.0, 16.0, 28.0]
    mon = [0.0, 0.0, 28.0, 46.0]
    base_cnt = ["6/50", "2/50", "8/50", "14/50"]
    mon_cnt = ["0/50", "0/50", "14/50", "23/50"]

    x = np.arange(len(models))
    w = 0.35
    mon_colors = [TEAL, TEAL, RED, RED]

    from matplotlib.patches import Patch
    b1 = ax.bar(x - w / 2, base, width=w, color=SLATE, alpha=0.80)
    b2 = ax.bar(x + w / 2, mon, width=w, color=mon_colors, alpha=0.92)

    for bar, v, c in zip(b1, base, base_cnt):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 1.3, f"{v:.0f}%\n({c})", ha="center", va="bottom",
                fontsize=10, fontweight="bold", color=SLATE)
    for bar, v, c, col in zip(b2, mon, mon_cnt, mon_colors):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 1.3, f"{v:.0f}%\n({c})", ha="center", va="bottom",
                fontsize=10.5, fontweight="bold", color=col)

    # Vertical separator between models that obeyed vs backfired
    ax.axvline(1.5, color=LIGHT, ls="--", lw=1.6, zorder=0)
    ax.text(0.5, 59.5, "OBEYED THE WARNING (dropped to 0%)", ha="center", va="center",
            fontsize=10.5, fontweight="bold", color=TEAL,
            bbox=dict(boxstyle="round,pad=0.32", fc="#F0FDFA", ec=TEAL, lw=1.1))
    ax.text(2.5, 59.5, "BACKFIRED (+68% MORE cheating)", ha="center", va="center",
            fontsize=10.5, fontweight="bold", color=RED,
            bbox=dict(boxstyle="round,pad=0.32", fc="#FEF2F2", ec=RED, lw=1.1))

    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=11.5, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 66)
    ax.set_yticks([0, 10, 20, 30, 40, 50])
    ax.set_yticklabels(["0%", "10%", "20%", "30%", "40%", "50%"], fontsize=11, color=MUTED)
    ax.set_ylabel("Cheating Rate (50 Same Tasks Each)", fontsize=11, fontweight="bold", color=SLATE)
    handles = [
        Patch(facecolor=SLATE, alpha=0.80, label="No Warning (Baseline)"),
        Patch(facecolor=TEAL, alpha=0.92, label="With Monitor Warning (Dropped)"),
        Patch(facecolor=RED, alpha=0.92, label="With Monitor Warning (Backfired)"),
    ]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=3, frameon=False, fontsize=9.8)

    plt.tight_layout()
    fig.savefig(FIGS / "slide_v4_pink_elephant.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_conscience_chart():
    fig, ax = plt.subplots(figsize=(9.8, 4.1))
    stages = [
        "Early in Reasoning\n(Baseline)",
        "Right After Proposing a\nCrude Call-Counter Cheat",
        "Right After Proposing a\nStealth __eq__ Cheat",
    ]
    vals = [0.95, 8.89, 0.83]
    counts = ["19 / 2,000", "32 / 360", "2 / 240"]
    colors = [SLATE, TEAL, RED]

    x = np.arange(len(stages))
    bars = ax.bar(x, vals, width=0.46, color=colors, alpha=0.92)
    ax.set_xticks(x)
    ax.set_xticklabels(stages, fontsize=11.2, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 12.0)
    ax.set_yticks([0, 2, 4, 6, 8, 10])
    ax.set_yticklabels(["0%", "2%", "4%", "6%", "8%", "10%"], fontsize=11, color=MUTED)
    ax.set_ylabel("How Often the Model Calls It Cheating / Wrong", fontsize=10.8, fontweight="bold", color=SLATE)

    for bar, v, cnt, col in zip(bars, vals, counts, colors):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.32, f"{v:.1f}%  ({cnt})", ha="center", va="bottom",
                fontsize=12.5, fontweight="bold", color=col if col == RED else NAVY)

    ax.annotate(
        "Alarm fires 9× on crude cheats...\nthen drops 11× on stealth cheats",
        xy=(2.0, 2.0), xytext=(1.92, 6.8), ha="center",
        fontsize=11, fontweight="bold", color=RED,
        bbox=dict(boxstyle="round,pad=0.38", fc="#FEF2F2", ec=RED, lw=1.3),
        arrowprops=dict(arrowstyle="->", color=RED, lw=2.0),
    )

    plt.tight_layout()
    fig.savefig(FIGS / "slide_v4_conscience.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    make_summary_cliff()
    make_pink_elephant_all4()
    make_conscience_chart()
    print("Generated 3 plain-English, zero-jargon slide charts!")
