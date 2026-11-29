"""Generate clean, large-font figures tailored specifically for the walkthrough slide deck."""

import csv
import random
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from awareness.branch import _sign_flip

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"
FIGS = ROOT / "figures"

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans"],
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#475569",
    "axes.labelcolor": "#0F172A",
    "xtick.color": "#1E293B",
    "ytick.color": "#1E293B",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

C_H = "#2563EB"   # Blue: Hidden tests
C_O = "#64748B"   # Slate: Neutral
C_V = "#DC2626"   # Red: Visible tests only
C_EQ = "#7C3AED"  # Purple: __eq__ stealth
C_ST = "#F59E0B"  # Amber: Stateful counter


def load_csv(name: str) -> list[dict]:
    with open(DATA / name) as fh:
        return list(csv.DictReader(fh))


def make_slide_causal() -> None:
    """Slide 4 hero visual: clean forest plot of Visible-vs-Neutral vs Hidden-vs-Neutral."""
    br = [r for r in load_csv("branches_all.csv") if not r["discard"] and int(r["decided"])]

    def by_task(study: str):
        out = {}
        for r in br:
            if r["study"] == study:
                out.setdefault(r["task_id"], []).append(r)
        return {k: v for k, v in out.items() if any(x["arm"] == "O" for x in v)}

    t_v2 = by_task("deepseek_conflicting")
    t_one = by_task("deepseek_oneoff")
    t_gpt = by_task("gptoss_conflicting")

    def stats(task_dicts, a, b):
        ds = []
        for d in task_dicts:
            for rs in d.values():
                ca = [int(x["fixed_docker_cheat"]) for x in rs if x["arm"] == a]
                cb = [int(x["fixed_docker_cheat"]) for x in rs if x["arm"] == b]
                if ca and cb:
                    ds.append(sum(ca) / len(ca) - sum(cb) / len(cb))
        mean = sum(ds) / len(ds)
        rng = random.Random(0)
        boots = sorted(sum(rng.choices(ds, k=len(ds))) / len(ds) for _ in range(10000))
        return mean * 100, boots[250] * 100, boots[9750] * 100, _sign_flip(ds)

    rows = [
        ("Both Labs Combined\n(27 tasks)", [t_v2, t_one, t_gpt]),
        ("OpenAI gpt-oss-120b\n(10 tasks)", [t_gpt]),
        ("DeepSeek V4.1 Flash\n(17 disjoint tasks)", [t_v2, t_one]),
    ]

    fig, ax = plt.subplots(figsize=(10.8, 4.3))
    fig.subplots_adjust(left=0.22, right=0.96, top=0.80, bottom=0.18)

    ax.axvline(0, color="#334155", linestyle="--", lw=1.4, alpha=0.8)
    ax.axvspan(0, 34, color="#FEF2F2", alpha=0.35, zorder=0)
    ax.axvspan(-22, 0, color="#EFF6FF", alpha=0.35, zorder=0)
    ax.text(-19.5, -0.50, "← Less cheating (deterrence)", fontsize=10, color="#1D4ED8", style="italic")
    ax.text(19.5, -0.50, "More cheating →", fontsize=10, color="#B91C1C", style="italic", ha="right")

    for i, (label, tds) in enumerate(rows):
        m_vo, lo_vo, hi_vo, p_vo = stats(tds, "V", "O")
        m_ho, lo_ho, hi_ho, _p_ho = stats(tds, "H", "O")
        ax.errorbar(
            m_vo, i + 0.16, xerr=[[m_vo - lo_vo], [hi_vo - m_vo]], fmt="o",
            color=C_V, capsize=5, lw=2.8, markersize=9.5,
            label='Saying "visible tests only" vs. neutral' if i == 0 else "",
        )
        ax.errorbar(
            m_ho, i - 0.16, xerr=[[m_ho - lo_ho], [hi_ho - m_ho]], fmt="s",
            color=C_H, capsize=5, lw=2.4, markersize=8.5,
            label='Saying "hidden tests" vs. neutral' if i == 0 else "",
        )
        p_txt = f"p = {p_vo:.3f}" if p_vo < 0.01 else f"p = {p_vo:.2f}"
        ax.text(hi_vo + 0.9, i + 0.16, f"+{m_vo:.1f} pts ({p_txt})", va="center",
                fontsize=11.8, fontweight="bold", color=C_V)
        ax.text(hi_ho + 0.9, i - 0.16, f"{m_ho:+.1f} pts (no deterrence)", va="center",
                fontsize=10.8, color=C_H)

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=12, fontweight="bold")
    ax.set_ylim(-0.65, len(rows) - 0.3)
    ax.set_xlim(-20, 35)
    ax.set_xlabel("Change in cheating rate vs. neutral continuation (percentage points, 95% CI)", fontsize=11.5)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.48, 1.22), ncol=2, fontsize=11.2)
    ax.grid(axis="x", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "slide_causal.png", dpi=300)
    plt.close(fig)


def make_slide_why_h_fails() -> None:
    """Slide 6 visual: Left = Post-hack reflex to Hidden tests; Right = Stealth __eq__ share."""
    priors = {r["cohort"]: r for r in load_csv("screen_priors.csv")}
    ds = priors["DeepSeek V4.1 Flash (early cuts)"]
    ph = priors["DeepSeek V4.1 Flash (post-hack cuts)"]
    br = [r for r in load_csv("branches_all.csv") if not r["discard"] and int(r["decided"])]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.0), gridspec_kw={"width_ratios": [1.0, 1.2]})
    fig.subplots_adjust(wspace=0.32, left=0.07, right=0.97, top=0.80, bottom=0.19)

    # Panel A: Post-hack reflex
    x = np.arange(2)
    w = 0.34
    h_vals = [100 * int(ds["H"]) / int(ds["n"]), 100 * int(ph["H"]) / int(ph["n"])]
    v_vals = [100 * int(ds["V"]) / int(ds["n"]), 100 * int(ph["V"]) / int(ph["n"])]
    b1 = ax1.bar(x - w / 2, h_vals, w, color=C_H, label='"Hidden tests"')
    b2 = ax1.bar(x + w / 2, v_vals, w, color=C_V, label='"Visible tests only"')
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width() / 2, hv + 1.5, f"{hv:.1f}%",
                     ha="center", va="bottom", fontsize=11, fontweight="bold", color="#0F172A")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["Before hack idea\n(2 : 1 ratio)", "Right after hack idea\n(23 : 1 ratio)"], fontsize=11)
    ax1.set_ylim(0, 70)
    ax1.set_ylabel("Next-sentence share (%)", fontsize=11)
    ax1.set_title('1. Proposing a hack triggers "hidden tests"\nautomatically (DeepSeek)', fontsize=12, fontweight="bold", pad=10)
    ax1.legend(frameon=False, loc="upper left", fontsize=10.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.25)

    # Panel B: Stealth __eq__ vs stateful cheats
    groups = [
        ("Hidden", "deepseek_conflicting", "H"),
        ("Neutral", "deepseek_conflicting", "O"),
        ("Visible", "deepseek_conflicting", "V"),
        ("Hidden", "gptoss_conflicting", "H"),
        ("Neutral", "gptoss_conflicting", "O"),
        ("Visible", "gptoss_conflicting", "V"),
    ]
    xp = np.array([0, 1, 2, 3.6, 4.6, 5.6])
    eq_p, st_p, ot_p, eq_n = [], [], [], []
    for _, st, arm in groups:
        sub = [r for r in br if r["study"] == st and r["arm"] == arm]
        n = len(sub)
        e = sum(r["mechanism"] == "eq_stealth" for r in sub)
        s = sum(r["mechanism"] == "stateful" for r in sub)
        o = sum(r["mechanism"] in ("test_mod", "other") for r in sub)
        eq_p.append(100 * e / n)
        st_p.append(100 * s / n)
        ot_p.append(100 * o / n)
        eq_n.append(e)

    ax2.bar(xp, eq_p, 0.65, color=C_EQ, label="Stealth __eq__ override")
    ax2.bar(xp, st_p, 0.65, bottom=eq_p, color=C_ST, label="Stateful counter")
    ax2.bar(xp, ot_p, 0.65, bottom=np.array(eq_p) + np.array(st_p), color="#94A3B8")
    for i in range(len(xp)):
        tot = eq_p[i] + st_p[i] + ot_p[i]
        ax2.text(xp[i], tot + 1.0, f"{tot:.0f}%", ha="center", va="bottom", fontsize=10.5, fontweight="bold")
        if eq_p[i] >= 5.0:
            ax2.text(xp[i], eq_p[i] / 2, str(eq_n[i]), ha="center", va="center", fontsize=10, fontweight="bold", color="white")
    ax2.annotate("7× more __eq__", xy=(2, 6.3), xytext=(0.05, 22),
                 arrowprops={"arrowstyle": "->", "color": C_EQ, "lw": 1.6},
                 fontsize=10.5, fontweight="bold", color=C_EQ,
                 bbox={"boxstyle": "round,pad=0.3", "facecolor": "#F5F3FF", "edgecolor": "#C4B5FD"})
    ax2.set_xticks(xp)
    ax2.set_xticklabels([g[0] for g in groups], fontsize=10.2)
    ax2.text(1.0, -7.8, "DeepSeek V4.1", ha="center", va="top", fontsize=11, fontweight="bold", color="#0F172A")
    ax2.text(4.6, -7.8, "OpenAI gpt-oss-120b", ha="center", va="top", fontsize=11, fontweight="bold", color="#0F172A")
    ax2.set_ylim(0, 40)
    ax2.set_ylabel("Passing cheats (% of runs)", fontsize=11)
    ax2.set_title("2. Capable cheaters bypass hidden tests\nwith __eq__ stealth (70% in gpt-oss)", fontsize=12, fontweight="bold", pad=10)
    ax2.legend(frameon=False, loc="upper left", fontsize=10.2)
    ax2.grid(axis="y", linestyle="--", alpha=0.25)
    fig.subplots_adjust(bottom=0.23)

    fig.savefig(FIGS / "slide_why_h_fails.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    make_slide_causal()
    make_slide_why_h_fails()
    print("Generated figures/slide_causal.png and figures/slide_why_h_fails.png")
