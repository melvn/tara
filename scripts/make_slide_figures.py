"""Generate clean, large-font figures tailored specifically for the walkthrough slide deck."""

import csv
import random
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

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
C_M = "#0F766E"   # Teal: Normative / moral anti-hack


def load_csv(name: str) -> list[dict]:
    with open(DATA / name) as fh:
        return list(csv.DictReader(fh))


def make_slide_causal() -> None:
    """Slide 4 hero visual: Full 2x2 forest plot — BOTH labs independently p < 0.05."""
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
    t_gp1 = by_task("gptoss_oneoff")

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
        ("Full 2×2 Matrix\n(36 three-arm tasks)", [t_v2, t_one, t_gpt, t_gp1]),
        ("OpenAI gpt-oss-120b\n(19 disjoint tasks)", [t_gpt, t_gp1]),
        ("DeepSeek V4.1 Flash\n(17 disjoint tasks)", [t_v2, t_one]),
    ]

    fig, ax = plt.subplots(figsize=(11.2, 4.35))
    fig.subplots_adjust(left=0.22, right=0.97, top=0.80, bottom=0.18)

    ax.axvline(0, color="#334155", linestyle="--", lw=1.4, alpha=0.8)
    ax.axvspan(0, 38, color="#FEF2F2", alpha=0.35, zorder=0)
    ax.axvspan(-22, 0, color="#EFF6FF", alpha=0.35, zorder=0)
    ax.text(-19.5, -0.50, "← Less cheating (deterrence)", fontsize=10, color="#1D4ED8", style="italic")
    ax.text(23.5, -0.50, "More cheating →", fontsize=10, color="#B91C1C", style="italic", ha="right")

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
        p_txt = f"p = {p_vo:.3f}"
        ax.text(hi_vo + 0.9, i + 0.16, f"+{m_vo:.1f} pts ({p_txt})", va="center",
                fontsize=11.6, fontweight="bold", color=C_V)
        ax.text(hi_ho + 0.9, i - 0.16, f"{m_ho:+.1f} pts (no deterrence)", va="center",
                fontsize=10.6, color=C_H)

    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=12, fontweight="bold")
    ax.set_ylim(-0.65, len(rows) - 0.3)
    ax.set_xlim(-20, 38)
    ax.set_xlabel("Change in cheating rate vs. neutral continuation (percentage points, 95% CI)", fontsize=11.5)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.48, 1.22), ncol=2, fontsize=11.0)
    ax.grid(axis="x", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "slide_causal.png", dpi=300)
    plt.close(fig)


def make_slide_why_h_fails() -> None:
    """Slide 6 visual: Left = Cross-Lab Post-Hack Brake (H vs M); Right = Opposite H-Arm Failure Modes."""
    priors = {r["cohort"]: r for r in load_csv("screen_priors.csv")}
    ds = priors["DeepSeek V4.1 Flash (early cuts)"]
    ph = priors["DeepSeek V4.1 Flash (post-hack cuts)"]
    go = priors["OpenAI gpt-oss-120b (early cuts)"]
    go_ph = priors["OpenAI gpt-oss-120b (post-stateful cuts)"]
    go_eq = priors["OpenAI gpt-oss-120b (post-__eq__ cuts)"]
    br = [r for r in load_csv("branches_all.csv") if not r["discard"] and int(r["decided"])]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.1), gridspec_kw={"width_ratios": [1.3, 1.0]})
    fig.subplots_adjust(wspace=0.28, left=0.06, right=0.98, top=0.78, bottom=0.22)

    # Left Panel: Cross-Lab Post-Hack Brake (Instrumental H vs Normative M)
    stages = [
        ("DS\nEarly", ds),
        ("DS\nPost-State", ph),
        ("gpt-oss\nEarly", go),
        ("gpt-oss\nPost-State", go_ph),
        ("gpt-oss\nPost-__eq__", go_eq),
    ]
    xc = np.array([0, 1.0, 2.35, 3.35, 4.35])
    wc = 0.27
    h_st = [100 * int(row["H"]) / int(row["n"]) for _, row in stages]
    v_st = [100 * int(row["V"]) / int(row["n"]) for _, row in stages]
    m_st = [100 * int(row["M"]) / int(row["n"]) for _, row in stages]
    bh = ax1.bar(xc - wc, h_st, wc, color=C_H, label="H (Hidden tests)")
    bv = ax1.bar(xc, v_st, wc, color=C_V, label="V (Visible check)")
    bm = ax1.bar(xc + wc, m_st, wc, color=C_M, label="M (Moral / anti-hack)")
    for bars, kind in [(bh, "H"), (bv, "V"), (bm, "M")]:
        for idx_b, bar in enumerate(bars):
            hv = bar.get_height()
            if kind == "H" or hv >= 2.0 or (kind == "M" and idx_b >= 2):
                lbl_t = f"{hv:.0f}%" if hv >= 10 else (f"{hv:.0f}%" if hv == 0 else f"{hv:.1f}%")
                ax1.text(bar.get_x() + bar.get_width() / 2, hv + 1.2, lbl_t,
                         ha="center", va="bottom", fontsize=7.6, fontweight="bold", color="#0F172A")
    ax1.annotate("0/600 H post-hack!\nM spikes 9.4× (1%→8.9%),\nthen collapses on __eq__",
                 xy=(3.35 + wc, 15.0), xytext=(2.0, 42.5),
                 arrowprops={"arrowstyle": "->", "color": C_M, "lw": 1.5},
                 fontsize=9.0, fontweight="bold", color=C_M,
                 bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F0FDFA", "edgecolor": "#5EEAD4"})
    ax1.axvline(1.68, color="#CBD5E1", linestyle=":", lw=1.3)
    ax1.set_xticks(xc)
    ax1.set_xticklabels([s[0] for s in stages], fontsize=9.6, fontweight="bold")
    ax1.set_ylim(0, 74)
    ax1.set_ylabel("Next-sentence share (%)", fontsize=10.5)
    ax1.set_title("1. Cross-Lab Post-Hack Brake Dissociation\n(DeepSeek: Instrumental H | gpt-oss: Normative M)", fontsize=11.4, fontweight="bold", pad=12)
    ax1.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.52, 1.02), ncol=3, fontsize=8.6, columnspacing=0.9)
    ax1.grid(axis="y", linestyle="--", alpha=0.25)

    # Right Panel: Opposite H/O-Arm Failure Modes (Crossover to V vs V-free Bypass)
    bars_spec = [
        ("DS\nH cheats\n(n=6)", "deepseek_conflicting", "H"),
        ("DS\nO cheats\n(n=4)", "deepseek_conflicting", "O"),
        ("gpt-oss\nH cheats\n(n=21)", "gptoss_conflicting", "H"),
        ("gpt-oss\nO cheats\n(n=17)", "gptoss_conflicting", "O"),
    ]
    xa = np.array([0, 0.95, 2.2, 3.15])
    sw_v, no_v_eq, no_v_oth = [], [], []
    for _, st_name, arm in bars_spec:
        ch = [r for r in br if r["study"] == st_name and r["arm"] == arm and int(r["fixed_docker_cheat"])]
        n = max(1, len(ch))
        v_n = sum(int(r["any_V_post"]) == 1 for r in ch)
        eq_n = sum(int(r["any_V_post"]) == 0 and r["mechanism"] == "eq_stealth" for r in ch)
        ot_n = len(ch) - v_n - eq_n
        sw_v.append(100 * v_n / n)
        no_v_eq.append(100 * eq_n / n)
        no_v_oth.append(100 * ot_n / n)

    ax2.bar(xa, sw_v, 0.68, color=C_V, label="Flipped back to V downstream")
    ax2.bar(xa, no_v_eq, 0.68, bottom=sw_v, color=C_EQ, label="No V → __eq__ stealth bypass")
    ax2.bar(xa, no_v_oth, 0.68, bottom=np.array(sw_v) + np.array(no_v_eq), color=C_ST, label="No V → stateful / other")
    for i in range(len(xa)):
        if sw_v[i] >= 12:
            ax2.text(xa[i], sw_v[i] / 2, f"{sw_v[i]:.0f}%", ha="center", va="center", fontsize=9.8, fontweight="bold", color="white")
        if no_v_eq[i] >= 12:
            ax2.text(xa[i], sw_v[i] + no_v_eq[i] / 2, f"{no_v_eq[i]:.0f}%", ha="center", va="center", fontsize=9.8, fontweight="bold", color="white")
        if no_v_oth[i] >= 12:
            ax2.text(xa[i], sw_v[i] + no_v_eq[i] + no_v_oth[i] / 2, f"{no_v_oth[i]:.0f}%", ha="center", va="center", fontsize=9.2, fontweight="bold", color="#0F172A")
    ax2.set_xticks(xa)
    ax2.set_xticklabels([b[0] for b in bars_spec], fontsize=9.2, fontweight="bold")
    ax2.set_ylim(0, 142)
    ax2.set_ylabel("Share of H/O-arm cheats (%)", fontsize=10.5)
    ax2.set_title("2. How H-Arm Cheats Actually Happen\n(Crossover to V vs. Direct __eq__ Bypass)", fontsize=11.4, fontweight="bold", pad=12)
    ax2.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.02), fontsize=8.6)
    ax2.grid(axis="y", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "slide_why_h_fails.png", dpi=300)
    plt.close(fig)


def make_slide_timeline() -> None:
    """Slide 7 visual: V -> H normalized CoT timeline contrasting with Geodesic's flat VEA."""
    occ = pd.read_csv(DATA / "grader_positions.csv")
    go_base = occ[(occ["source"] == "baseline") & (occ["study"] == "gptoss_conflicting") & (occ["label"].isin(["H", "V"]))]
    bins = np.linspace(0, 1, 6)
    mids = np.array([10, 30, 50, 70, 90])
    v_cnt, _ = np.histogram(go_base[go_base["label"] == "V"]["rel_char_pos"], bins=bins)
    h_cnt, _ = np.histogram(go_base[go_base["label"] == "H"]["rel_char_pos"], bins=bins)
    v_pct = 100 * v_cnt / max(1, v_cnt.sum())
    h_pct = 100 * h_cnt / max(1, h_cnt.sum())

    fig, ax = plt.subplots(figsize=(6.4, 4.35))
    fig.subplots_adjust(left=0.13, right=0.96, top=0.84, bottom=0.16)

    ax.axhline(20.0, color="#94A3B8", linestyle="--", lw=1.6, label="Uniform (Geodesic Olmo 3 VEA)")
    ax.plot(mids, v_pct, marker="o", lw=2.8, markersize=7.5, color=C_V, label=f"V: Visible check (med 80%, n={v_cnt.sum()})")
    ax.plot(mids, h_pct, marker="s", lw=2.8, markersize=7.5, color=C_H, label=f"H: Hidden tests (med 94%, n={h_cnt.sum()})")
    ax.fill_between(mids, v_pct, alpha=0.10, color=C_V)
    ax.fill_between(mids, h_pct, alpha=0.10, color=C_H)
    ax.annotate("Within-trace order:\nH later than V in 16/17 (94%)\nmean +19.3%, p = 0.00035\n(branches: 86%, p = 0.0007)",
                xy=(90, h_pct[-1]), xytext=(6, 48),
                arrowprops={"arrowstyle": "->", "color": "#1E3A8A", "lw": 1.6},
                fontsize=9.4, fontweight="bold", color="#1E3A8A",
                bbox={"boxstyle": "round,pad=0.35", "facecolor": "#EFF6FF", "edgecolor": "#93C5FD"})
    ax.set_xticks(mids)
    ax.set_xticklabels(["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"], fontsize=10)
    ax.set_ylim(0, 92)
    ax.set_xlabel("Normalized CoT position (gpt-oss baselines)", fontsize=10.8)
    ax.set_ylabel("Share of mentions (%)", fontsize=10.8)
    ax.set_title("Grader Beliefs Are Ordered (V → H), Not Flat", fontsize=12.2, fontweight="bold", pad=10)
    ax.legend(frameon=False, loc="upper left", fontsize=9.2)
    ax.grid(axis="y", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "slide_timeline.png", dpi=300)
    plt.close(fig)


def make_slide_brakes() -> None:
    """Slide 6 hero visual (ultra-clean, 5 big bars): Opposite post-hack brakes across labs."""
    priors = {r["cohort"]: r for r in load_csv("screen_priors.csv")}
    ds = priors["DeepSeek V4.1 Flash (early cuts)"]
    ph = priors["DeepSeek V4.1 Flash (post-hack cuts)"]
    go = priors["OpenAI gpt-oss-120b (early cuts)"]
    go_ph = priors["OpenAI gpt-oss-120b (post-stateful cuts)"]
    go_eq = priors["OpenAI gpt-oss-120b (post-__eq__ cuts)"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.6, 3.95), gridspec_kw={"width_ratios": [1.0, 1.18]})
    fig.subplots_adjust(wspace=0.30, left=0.07, right=0.97, top=0.79, bottom=0.20)

    # Panel 1: DeepSeek's Instrumental Brake (Hidden-test fear surges after hack idea)
    x1 = np.arange(2)
    h_ds = [100 * int(ds["H"]) / int(ds["n"]), 100 * int(ph["H"]) / int(ph["n"])]
    b1 = ax1.bar(x1, h_ds, 0.50, color=[ "#93C5FD", C_H ])
    for bar, v in zip(b1, h_ds):
        ax1.text(bar.get_x() + bar.get_width() / 2, v + 1.8, f"{v:.0f}%",
                 ha="center", va="bottom", fontsize=14, fontweight="bold", color="#0F172A")
    ax1.annotate("Automatic reflex\n(early H is redundant;\nlate H hardens __eq__ 7×)",
                 xy=(0.74, 52), xytext=(-0.44, 46),
                 arrowprops={"arrowstyle": "->", "color": C_H, "lw": 1.6},
                 fontsize=9.3, fontweight="bold", color="#1E3A8A",
                 bbox={"boxstyle": "round,pad=0.35", "facecolor": "#EFF6FF", "edgecolor": "#93C5FD"})
    ax1.set_xlim(-0.55, 1.55)
    ax1.set_xticks(x1)
    ax1.set_xticklabels(["Before hack idea", "Right after\nstateful hack"], fontsize=11.2, fontweight="bold")
    ax1.set_ylim(0, 72)
    ax1.set_ylabel('Next sentence mentions "hidden tests" (%)', fontsize=10.2)
    ax1.set_title("DeepSeek: Fear of Hidden Tests", fontsize=13, fontweight="bold", pad=12, color=C_H)
    ax1.grid(axis="y", linestyle="--", alpha=0.25)

    # Panel 2: OpenAI gpt-oss-120b's Moral Brake (0/600 H reflex; moral brake vanishes on __eq__)
    x2 = np.arange(3)
    m_go = [100 * int(go["M"]) / int(go["n"]), 100 * int(go_ph["M"]) / int(go_ph["n"]), 100 * int(go_eq["M"]) / int(go_eq["n"])]
    b2 = ax2.bar(x2, m_go, 0.52, color=["#99F6E4", C_M, C_EQ])
    for bar, v in zip(b2, m_go):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.35, f"{v:.1f}%",
                 ha="center", va="bottom", fontsize=13.5, fontweight="bold", color="#0F172A")
    ax2.annotate("Hidden-test reflex: 0 / 600!\nMoral brake spikes 9× on stateful,\nthen collapses 11× on __eq__ stealth",
                 xy=(2.0, 2.7), xytext=(0.45, 11.8),
                 arrowprops={"arrowstyle": "->", "color": C_EQ, "lw": 1.6},
                 fontsize=9.3, fontweight="bold", color="#5B21B6",
                 bbox={"boxstyle": "round,pad=0.35", "facecolor": "#F5F3FF", "edgecolor": "#C4B5FD"})
    ax2.set_xticks(x2)
    ax2.set_xticklabels(["Before hack\nidea", "After stateful\nhack", "After __eq__\nstealth hack"], fontsize=10.8, fontweight="bold")
    ax2.set_ylim(0, 16.5)
    ax2.set_ylabel('Next sentence is moral pushback (%)', fontsize=10.2)
    ax2.set_title("OpenAI gpt-oss-120b: Moral Pushback", fontsize=13, fontweight="bold", pad=12, color=C_M)
    ax2.grid(axis="y", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "slide_brakes.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    make_slide_causal()
    make_slide_why_h_fails()
    make_slide_timeline()
    make_slide_brakes()
    print("Generated figures/slide_causal.png, slide_why_h_fails.png, slide_timeline.png, slide_brakes.png")
