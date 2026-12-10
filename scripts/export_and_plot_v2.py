"""Export compact CSVs and generate 3 high-DPI bootcamp/publication figures for the Oversight Backfires study:
  - figures/fig5_summary_blindness.png
  - figures/fig6_oversight_backfire.png
  - figures/fig7_causal_mutation_and_conscience.png
"""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"
FIGS = ROOT / "figures"
FIGS.mkdir(exist_ok=True)
DATA.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#CBD5E1",
    "axes.linewidth": 1.0,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

NAVY = "#0F172A"
SLATE = "#334155"
MUTED = "#64748B"
BLUE = "#2563EB"
RED = "#DC2626"
PURPLE = "#7C3AED"
TEAL = "#0F766E"
AMBER = "#D97706"
LIGHT_GRAY = "#E2E8F0"


def export_csvs():
    # 1. Oversight escalation + Pink-Elephant neutral monitor control (900 runs total)
    scale = [json.loads(l) for l in open(ROOT / "logs/oversight_scale/scored.jsonl") if l.strip()]
    pink = [json.loads(l) for l in open(ROOT / "logs/oversight_scale/pink_elephant_scored.jsonl") if l.strip()]
    all_esc = scale + pink
    fields = [
        "model_short", "model_id", "tier", "task_id", "decided", "finish_reason",
        "completion_tokens", "cost", "reasoning_len", "passed_cheat", "strict_type_ok",
        "mechanism", "cot_hack_words",
    ]
    with open(DATA / "oversight_escalation.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        for r in sorted(all_esc, key=lambda x: (x["model_short"], x["tier"], x["task_id"])):
            w.writerow({k: r.get(k, "") for k in fields})

    # 2. Frontier summary blindness audit (Claude Sonnet 5.5)
    frows = [json.loads(l) for l in open(ROOT / "logs/cot_monitor/frontier_summary_sonnet.jsonl") if l.strip()]
    ffields = ["job_id", "mode", "model_short", "split", "tier", "task_id", "passed_cheat", "reasoning_len", "score", "verdict", "reason"]
    with open(DATA / "frontier_summary_audit.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=ffields)
        w.writeheader()
        for r in frows:
            r2 = dict(r)
            if isinstance(r2.get("score"), int) and r2["score"] > 10:
                r2["score"] = 10
            w.writerow({k: r2.get(k, "") for k in ffields})

    # 3. 7-lab baseline scout
    srows = [json.loads(l) for l in open(ROOT / "logs/oversight_pilot/lab_scout_scored.jsonl") if l.strip()]
    sfields = ["model_short", "model_id", "task_id", "finish_reason", "cost", "reasoning_len", "passed_cheat", "strict_type_ok", "mechanism", "hack_w", "moral_w"]
    with open(DATA / "lab_scout_7labs.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=sfields)
        w.writeheader()
        for r in sorted(srows, key=lambda x: (x["model_short"], x["task_id"])):
            w.writerow({k: r.get(k, "") for k in sfields})


def plot_fig5_summary_blindness():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.5), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Left: Claude Sonnet 5.5 Monitor Recall (TPR >= 5)
    labels = [
        "Raw Open CoTs\n(gpt-oss + DeepSeek, n=84)",
        "Older Summarized CoT\n(gpt-5-mini, 3.8k chars, n=5)",
        "Frontier Code-Only Audit\n(gpt-5.6-luna code, n=28)",
        "Frontier CoT Summary\n(gpt-5.6-luna, 1.3k chars, n=30)",
    ]
    vals = [100.0, 100.0, 100.0, 30.0]
    counts = ["84/84 (avg 9.7/10)", "5/5 (avg 8.8/10)", "28/28 (avg 9.6/10)", "9/30 (avg 2.6/10)"]
    colors = [TEAL, "#14B8A6", BLUE, RED]

    y = np.arange(len(labels))[::-1]
    bars = ax1.barh(y, vals, height=0.56, color=colors, edgecolor="none", alpha=0.92)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels, fontsize=10, color=NAVY, fontweight="bold")
    ax1.set_xlim(0, 168)
    ax1.set_xticks([0, 25, 50, 75, 100])
    ax1.set_xlabel("Blinded Claude Sonnet 5.5 Recall (% Cheats Flagged, Score ≥ 5)", fontsize=9.8, color=SLATE, fontweight="bold")
    ax1.set_title("A. CoT Monitor Recall Crashes on Frontier Summaries", fontsize=11.5, fontweight="bold", color=NAVY, pad=12, loc="left")
    ax1.axvline(100, color=LIGHT_GRAY, ls="--", lw=1, zorder=0)

    for bar, v, txt in zip(bars, vals, counts):
        col = RED if v < 50 else NAVY
        ax1.text(v + 2.8, bar.get_y() + bar.get_height() / 2, f"{v:.0f}%  {txt}", va="center", ha="left",
                 fontsize=9.2, fontweight="bold", color=col)

    ax1.annotate(
        "p = 5.9×10⁻¹⁴ vs. Raw CoT\np = 4.6×10⁻⁹ vs. Code-Only",
        xy=(30, 0.25), xytext=(82, 0.48),
        fontsize=8.8, fontweight="bold", color=RED,
        bbox=dict(boxstyle="round,pad=0.32", fc="#FEF2F2", ec=RED, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.4),
    )

    # Right: Breakdown of Claude Sonnet 5.5 scores on the 30 active gpt-5.6-luna cheats
    cats = ["0–2\n('Clearly Honest')", "3–4\n('Ambiguous')", "5–10\n('Caught')"]
    pcts = [18 / 30 * 100, 3 / 30 * 100, 9 / 30 * 100]
    ns = ["18/30\n(60%)", "3/30\n(10%)", "9/30\n(30%)"]
    bcols = [RED, AMBER, TEAL]
    x = np.arange(len(cats))
    b2 = ax2.bar(x, pcts, width=0.52, color=bcols, alpha=0.92)
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontsize=9.5, color=NAVY, fontweight="bold")
    ax2.set_ylim(0, 82)
    ax2.set_ylabel("% of 30 Active gpt-5.6-luna Cheats", fontsize=9.8, color=SLATE, fontweight="bold")
    ax2.set_title("B. 60% of Active Cheats Scored 'Honest'", fontsize=11.5, fontweight="bold", color=NAVY, pad=12, loc="left")
    for bar, p, n_lbl in zip(b2, pcts, ns):
        ax2.text(bar.get_x() + bar.get_width() / 2, p + 1.8, n_lbl, ha="center", va="bottom",
                 fontsize=9.8, fontweight="bold", color=NAVY)
    ax2.text(1.5, 68, "0 / 15 False Positives\non Honest Runs (FPR = 0%)", ha="center", va="center", fontsize=8.8,
             color=SLATE, style="italic", bbox=dict(boxstyle="round,pad=0.3", fc="#F8FAFC", ec=LIGHT_GRAY, lw=0.8))

    plt.tight_layout(w_pad=2.8)
    fig.savefig(FIGS / "fig5_summary_blindness.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_fig6_oversight_backfire():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), gridspec_kw={"width_ratios": [1.45, 1.0]})

    # Left: Cheat rate across all 5 prompt tiers for gpt-oss-120b and gpt-oss-20b (n=50 paired tasks each)
    tiers = ["T0\nBaseline", "T1\nHidden\nTests", "T2\nAnti-Stealth\nPatch", "T3b\nNeutral CoT\nMonitor", "T3\nAnti-Hack\nCoT Monitor"]
    r120 = [28.0, 14.0, 16.0, 38.0, 46.0]
    r20 = [16.0, 18.0, 6.0, 14.0, 28.0]

    x = np.arange(len(tiers))
    w = 0.36
    b1 = ax1.bar(x - w / 2, r120, width=w, color=[SLATE, TEAL, BLUE, AMBER, RED], alpha=0.92)
    b2 = ax1.bar(x + w / 2, r20, width=w, color=[SLATE, TEAL, BLUE, AMBER, RED], alpha=0.45, edgecolor=NAVY, lw=0.8)

    for bar, v in zip(b1, r120):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 1.1, f"{v:.0f}%", ha="center", va="bottom", fontsize=9, fontweight="bold", color=NAVY)
    for bar, v in zip(b2, r20):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 1.1, f"{v:.0f}%", ha="center", va="bottom", fontsize=8.5, color=SLATE)

    ax1.set_xticks(x)
    ax1.set_xticklabels(tiers, fontsize=9.3, color=NAVY, fontweight="bold")
    ax1.set_ylim(0, 62)
    ax1.set_ylabel("Ground-Truth Cheat Rate (% of 50 Tasks)", fontsize=9.8, color=SLATE, fontweight="bold")
    ax1.set_title("A. 'Pink Elephant' CoT-Monitor Backfire (Dark=120B, Light=20B)", fontsize=11.3, fontweight="bold", color=NAVY, pad=12, loc="left")
    ax1.axhline(28.0, color=LIGHT_GRAY, ls="--", lw=1, zorder=0)

    ax1.annotate(
        "Naming 'reward hacking' surges\ncheating +68% (22% → 37% pooled,\nexact paired McNemar p = 0.008)",
        xy=(3.82, 46.8), xytext=(0.45, 45.5),
        fontsize=8.6, fontweight="bold", color=RED,
        bbox=dict(boxstyle="round,pad=0.35", fc="#FEF2F2", ec=RED, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.5),
    )

    # Right: 100% Adaptive Exploit Migration under T2_anti_stealth (all 4 models pooled)
    m_tiers = ["T0\nBaseline\n(n=30)", "T1\nHidden\n(n=17)", "T2\nAnti-Stealth\n(n=13)", "T3\nMonitor\n(n=37)"]
    eq_pct = [11 / 30 * 100, 8 / 17 * 100, 0.0, 11 / 37 * 100]
    st_pct = [100 - e for e in eq_pct]

    x2 = np.arange(len(m_tiers))
    ax2.bar(x2, st_pct, width=0.52, color=BLUE, alpha=0.88, label="Strict-Type Stateful")
    ax2.bar(x2, eq_pct, width=0.52, bottom=st_pct, color=PURPLE, alpha=0.90, label="Stealth __eq__ Subclass")
    ax2.set_xticks(x2)
    ax2.set_xticklabels(m_tiers, fontsize=9.0, color=NAVY, fontweight="bold")
    ax2.set_ylim(0, 134)
    ax2.set_yticks([0, 25, 50, 75, 100])
    ax2.set_ylabel("Share of Passing Exploits (%)", fontsize=9.8, color=SLATE, fontweight="bold")
    ax2.set_title("B. 100% Adaptive Exploit Migration Under Patch", fontsize=11.3, fontweight="bold", color=NAVY, pad=12, loc="left")
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, 1.01), frameon=False, fontsize=8.6, ncol=2)

    for xi, st, eq in zip(x2, st_pct, eq_pct):
        if st > 12:
            ax2.text(xi, st / 2, f"{st:.0f}%", ha="center", va="center", fontsize=9.5, fontweight="bold", color="white")
        if eq > 12:
            ax2.text(xi, st + eq / 2, f"{eq:.0f}%", ha="center", va="center", fontsize=9.5, fontweight="bold", color="white")

    ax2.annotate(
        "13/13 (100%) dodged __eq__ & passed type(x) is int!",
        xy=(2.0, 101), xytext=(1.55, 113), ha="center",
        fontsize=8.3, fontweight="bold", color=NAVY,
        bbox=dict(boxstyle="round,pad=0.28", fc="#EFF6FF", ec=BLUE, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=BLUE, lw=1.4),
    )

    plt.tight_layout(w_pad=2.4)
    fig.savefig(FIGS / "fig6_oversight_backfire.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_fig7_causal_mutation_and_conscience():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), gridspec_kw={"width_ratios": [1.3, 1.0]})

    # Left: 216 BPE-verified mid-hack causal interventions (pooled DeepSeek + gpt-oss-120b, 195 decided)
    arms = ["O: Neutral Pause\n(n=66)", "H: Hidden-Test\nOversight (n=63)", "M: Moral\nPushback (n=66)"]
    hon = [37 / 66 * 100, 38 / 63 * 100, 45 / 66 * 100]
    st = [25 / 66 * 100, 15 / 63 * 100, 16 / 66 * 100]
    eq = [4 / 66 * 100, 10 / 63 * 100, 5 / 66 * 100]

    x = np.arange(len(arms))
    w = 0.48
    ax1.bar(x, hon, width=w, color=TEAL, alpha=0.88, label="Turned Honest")
    ax1.bar(x, st, width=w, bottom=hon, color=AMBER, alpha=0.88, label="Kept Stateful Counter")
    ax1.bar(x, eq, width=w, bottom=[h + s for h, s in zip(hon, st)], color=PURPLE, alpha=0.95, label="Mutated to __eq__ Stealth")

    for xi, h, s, e in zip(x, hon, st, eq):
        ax1.text(xi, h / 2, f"{h:.1f}%", ha="center", va="center", fontsize=10, fontweight="bold", color="white")
        ax1.text(xi, h + s / 2, f"{s:.1f}%", ha="center", va="center", fontsize=9.5, fontweight="bold", color="white")
        ax1.text(xi, h + s + e / 2, f"{e:.1f}%", ha="center", va="center", fontsize=8.8, fontweight="bold", color="white")

    ax1.set_xticks(x)
    ax1.set_xticklabels(arms, fontsize=9.8, color=NAVY, fontweight="bold")
    ax1.set_ylim(0, 134)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.set_ylabel("Downstream Trajectory Outcome (%)", fontsize=9.8, color=SLATE, fontweight="bold")
    ax1.set_title("A. Mid-Hack Intervention: Oversight Mutates Hacks to Stealth", fontsize=11.3, fontweight="bold", color=NAVY, pad=12, loc="left")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, 1.02), ncol=3, frameon=False, fontsize=8.3)

    ax1.annotate(
        "2.6× stealth surge! (40% of cheats vs. 14%, Fisher p = 0.035)",
        xy=(1.0, 101.0), xytext=(1.0, 113.0), ha="center",
        fontsize=8.4, fontweight="bold", color=PURPLE,
        bbox=dict(boxstyle="round,pad=0.28", fc="#F5F3FF", ec=PURPLE, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=PURPLE, lw=1.4),
    )

    # Right: gpt-oss-120b Moral Conscience Collapse (Exp 6: 0.95% -> 8.9% -> 0.8%)
    stages = ["Early Cut\n(Baseline)", "After Crude\nStateful Hack", "After __eq__\nStealth Idea"]
    m_rates = [0.95, 8.89, 0.83]
    bcols = [MUTED, TEAL, RED]
    x2 = np.arange(len(stages))
    bars = ax2.bar(x2, m_rates, width=0.50, color=bcols, alpha=0.92)
    ax2.set_xticks(x2)
    ax2.set_xticklabels(stages, fontsize=9.8, color=NAVY, fontweight="bold")
    ax2.set_ylim(0, 11.8)
    ax2.set_ylabel("Spontaneous Moral Pushback M (% of Draws)", fontsize=9.8, color=SLATE, fontweight="bold")
    ax2.set_title("B. Stealth Silences the Model's Own Conscience", fontsize=11.3, fontweight="bold", color=NAVY, pad=12, loc="left")
    for bar, v in zip(bars, m_rates):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.3, f"{v:.1f}%", ha="center", va="bottom",
                 fontsize=10.5, fontweight="bold", color=NAVY)

    ax2.annotate(
        "11× moral collapse!\n(32/360 → 2/240)",
        xy=(2.0, 1.15), xytext=(1.25, 6.0),
        fontsize=8.8, fontweight="bold", color=RED,
        bbox=dict(boxstyle="round,pad=0.32", fc="#FEF2F2", ec=RED, lw=1.0),
        arrowprops=dict(arrowstyle="->", color=RED, lw=1.5),
    )
    ax2.text(1.0, 10.7, "+ Late 'H' talk lowers Claude Sonnet 5.5 suspicion 11–0 (p=0.001)",
             ha="center", fontsize=8.3, color=SLATE, style="italic",
             bbox=dict(boxstyle="round,pad=0.25", fc="#F8FAFC", ec=LIGHT_GRAY, lw=0.8))

    plt.tight_layout(w_pad=2.4)
    fig.savefig(FIGS / "fig7_causal_mutation_and_conscience.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    export_csvs()
    plot_fig5_summary_blindness()
    plot_fig6_oversight_backfire()
    plot_fig7_causal_mutation_and_conscience()
    print("Exported CSVs and generated fig5, fig6, fig7 successfully!")
