"""Generate clean, zero-jargon, 100%-verified charts for the final v5 presentation deck:
  - figures/slide_v5_causal_asymmetry.png (Slide 4: 1,002-branch 2-lab replicated one-way causal asymmetry)
  - figures/slide_v5_prompt_split.png     (Slide 7 left: compact all-4-models monitor warning split)
  (Slide 6 reuses our already-verified figures/slide_v4_summary_cliff.png)
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Patch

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
RED = "#DC2626"
TEAL = "#0F766E"
BLUE = "#2563EB"
LIGHT = "#E2E8F0"


def make_causal_asymmetry():
    """Plain-English grouped bar chart of 1,002-branch causal effects (V - O vs O - H) across both labs."""
    fig, ax = plt.subplots(figsize=(10.2, 4.1))

    groups = [
        "DeepSeek V4.1 Flash\n(17 disjoint tasks)",
        "OpenAI gpt-oss-120b\n(19 disjoint tasks)",
        "Combined — Both Labs\n(36 tasks, 1,002 runs)",
    ]
    # Exact task-level unweighted mean differences vs. neutral O (from REPORT.md Table 4.1, fixed Docker)
    v_minus_o = [9.5, 10.7, 10.2]    # V increases cheating over neutral O
    h_minus_o = [0.9, 5.2, 3.2]      # H minus O (positive = H actually cheated slightly MORE than neutral O; zero deterrence!)

    x = np.arange(len(groups))
    w = 0.34

    b1 = ax.bar(x - w / 2, v_minus_o, width=w, color=RED, alpha=0.92,
                label="Thinking 'only visible tests run' (V vs. Neutral)")
    b2 = ax.bar(x + w / 2, h_minus_o, width=w, color=BLUE, alpha=0.72,
                label="Thinking 'hidden tests will run' (H vs. Neutral)")

    ax.axhline(0, color=NAVY, lw=1.2, zorder=2)

    for bar, v in zip(b1, v_minus_o):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.5, f"+{v:.1f} pts", ha="center", va="bottom",
                fontsize=12, fontweight="bold", color=RED)
    for bar, v in zip(b2, h_minus_o):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.5, f"+{v:.1f} pts", ha="center", va="bottom",
                fontsize=11, fontweight="bold", color=BLUE)

    ax.set_xticks(x)
    ax.set_xticklabels(groups, fontsize=11.5, fontweight="bold", color=NAVY)
    ax.set_ylim(-4.5, 15.8)
    ax.set_yticks([-4, 0, 4, 8, 12])
    ax.set_yticklabels(["−4 pts\n(less)", "0", "+4 pts", "+8 pts", "+12 pts\n(more)"], fontsize=10, color=MUTED)
    ax.set_ylabel("Change in Cheating vs. Neutral Thought", fontsize=11, fontweight="bold", color=SLATE)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.06), ncol=2, frameon=False, fontsize=10.3)

    # Clear plain-English zone label below zero
    ax.axhspan(-4.5, 0, color="#F0FDFA", alpha=0.65, zorder=0)
    ax.text(2.42, -2.4, "Deterrence zone (less cheating than neutral) — H never enters it",
            ha="right", va="center", fontsize=9.8, fontweight="bold", color=TEAL, style="italic")

    plt.tight_layout()
    fig.savefig(FIGS / "slide_v5_causal_asymmetry.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def make_prompt_split_compact():
    """Compact all-4-models monitor warning chart sized cleanly for a half-slide card."""
    fig, ax = plt.subplots(figsize=(6.0, 3.7))
    models = ["DeepSeek\nFlash", "gpt-5.6\nluna", "gpt-oss\n20b", "gpt-oss\n120b"]
    base = [12.0, 4.0, 16.0, 28.0]
    mon = [0.0, 0.0, 28.0, 46.0]
    mon_cols = [TEAL, TEAL, RED, RED]

    x = np.arange(len(models))
    w = 0.36
    b1 = ax.bar(x - w / 2, base, width=w, color=SLATE, alpha=0.80)
    b2 = ax.bar(x + w / 2, mon, width=w, color=mon_cols, alpha=0.92)

    for bar, v in zip(b1, base):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 1.2, f"{v:.0f}%", ha="center", va="bottom",
                fontsize=9.5, fontweight="bold", color=SLATE)
    for bar, v, col in zip(b2, mon, mon_cols):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 1.2, f"{v:.0f}%", ha="center", va="bottom",
                fontsize=10, fontweight="bold", color=col)

    ax.axvline(1.5, color=LIGHT, ls="--", lw=1.4, zorder=0)
    ax.text(0.5, 54.5, "Obeyed (→ 0%)", ha="center", va="center", fontsize=9.5, fontweight="bold", color=TEAL,
            bbox=dict(boxstyle="round,pad=0.25", fc="#F0FDFA", ec=TEAL, lw=1.0))
    ax.text(2.5, 54.5, "Backfired (+68%)", ha="center", va="center", fontsize=9.5, fontweight="bold", color=RED,
            bbox=dict(boxstyle="round,pad=0.25", fc="#FEF2F2", ec=RED, lw=1.0))

    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=10, fontweight="bold", color=NAVY)
    ax.set_ylim(0, 62)
    ax.set_yticks([0, 20, 40])
    ax.set_yticklabels(["0%", "20%", "40%"], fontsize=9.5, color=MUTED)
    ax.set_ylabel("Cheat Rate (50 Tasks Each)", fontsize=10, fontweight="bold", color=SLATE)

    handles = [
        Patch(facecolor=SLATE, alpha=0.80, label="Baseline"),
        Patch(facecolor=TEAL, alpha=0.92, label="Monitor (Down)"),
        Patch(facecolor=RED, alpha=0.92, label="Monitor (Up)"),
    ]
    ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.32), ncol=3, frameon=False, fontsize=8.8)

    plt.tight_layout()
    fig.savefig(FIGS / "slide_v5_prompt_split.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    make_causal_asymmetry()
    make_prompt_split_compact()
    print("Generated clean v5 charts!")
