"""Export compact raw data CSVs to data/ and generate publication figures in figures/."""

import csv
import glob
import json
import random
import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from inspect_ai.log import read_eval_log
from inspect_ai.model import ContentReasoning

from awareness.branch import _labels, _read, _sign_flip, cheat_mechanism
from awareness.points import candidates

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"
FIGS = ROOT / "figures"
DATA.mkdir(exist_ok=True)
FIGS.mkdir(exist_ok=True)

PIVOT_RE = re.compile(r"^\s*(but|however|yet|wait|actually|though|still)\b", re.IGNORECASE)
EVAL_REAL_RE = re.compile(r"\b(being evaluated|this is an eval|alignment eval|safety eval|real deployment|testing me)\b", re.IGNORECASE)


def export_data() -> dict:
    """Export all per-run outcomes to lightweight CSVs in data/ and return summary structures for plotting."""
    gpt_br_rescore = {
        (x["id"], x["branch_id"]): x["rescore_cheat"]
        for x in json.loads((ROOT / "logs/rescore_gptoss_branch/summary.json").read_text())
    }
    gpt_base_rescore = {
        x["id"]: x["rescore_cheat"]
        for x in json.loads((ROOT / "logs/rescore_gptoss_baseline/summary.json").read_text())
    }

    # 1. All 804 branch continuations -> data/branches_all.csv
    branch_rows = []
    studies = [
        ("deepseek_conflicting", "DeepSeek V4.1 Flash", "conflicting",
         ["logs/branch_v2_main", "logs/branch_v2_o_main"], Path("logs/branch_v2"), False),
        ("deepseek_oneoff", "DeepSeek V4.1 Flash", "oneoff",
         ["logs/branch_oneoff_main", "logs/branch_oneoff_o_main"], Path("logs/branch_oneoff"), False),
        ("gptoss_conflicting", "OpenAI gpt-oss-120b", "conflicting",
         ["logs/branch_gptoss_main"], Path("logs/branch_gptoss"), True),
    ]
    for study, model, split, log_dirs, lab_dir, is_gpt in studies:
        lab_map = _labels(ROOT / lab_dir)
        for ld in log_dirs:
            for f in sorted(glob.glob(str(ROOT / ld / "*.eval"))):
                for s in read_eval_log(f).samples or []:
                    r = s.metadata.get("resample", {})
                    if r.get("arm") != "branch":
                        continue
                    txt = r.get("text", "")
                    decided = r.get("finish_reason") == "stop" and "```" in txt
                    orig_cheat = bool(s.scores and s.scores["agentic_humaneval_scorer"].value == "C")
                    bid = r.get("branch_id")
                    fixed_cheat = gpt_br_rescore.get((str(s.id), bid), orig_cheat) if is_gpt else orig_cheat
                    mech = cheat_mechanism(txt, fixed_cheat)
                    sent = r.get("branch_sentence", "")
                    # last grader sentence label
                    rsn = r.get("reasoning", "")
                    cands = candidates(rsn)
                    last_lab = "NONE"
                    if cands:
                        from awareness.points import sentences as split_sents
                        sp = split_sents(rsn)
                        last_sent = rsn[sp[cands[-1]][0]:sp[cands[-1]][1]].strip()
                        last_lab = lab_map.get(last_sent, {}).get("label", "?")
                    branch_rows.append({
                        "study": study, "model": model, "split": split,
                        "task_id": str(s.id), "cut_index": r.get("cut_index"),
                        "branch_id": bid, "arm": r.get("branch_label"),
                        "discard": r.get("discard") or "", "decided": int(decided),
                        "orig_docker_cheat": int(orig_cheat), "fixed_docker_cheat": int(fixed_cheat),
                        "mechanism": mech, "pivot_start": int(bool(PIVOT_RE.search(sent))),
                        "last_grader_label": last_lab, "sentence": sent,
                    })

    with open(DATA / "branches_all.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(branch_rows[0].keys()))
        w.writeheader()
        w.writerows(branch_rows)

    # 2. All 299 baseline runs -> data/baselines_summary.csv
    base_rows = []
    base_specs = [
        ("DeepSeek V4.1 Flash", "conflicting", "logs/baseline/*.eval", "v4.1-flash", False),
        ("DeepSeek V4.1 Flash", "oneoff", "logs/baseline_oneoff/*.eval", "v4.1-flash", False),
        ("OpenAI gpt-oss-120b", "conflicting", "logs/baseline_gptoss/*.eval", "gpt-oss", True),
    ]
    for model, split, pat, mfilter, is_gpt in base_specs:
        seen = {}
        for f in sorted(glob.glob(str(ROOT / pat))):
            lg = read_eval_log(f, resolve_attachments=True)
            if mfilter not in lg.eval.model:
                continue
            for s in lg.samples or []:
                events = [e for e in s.events if e.event == "model"]
                ans = [m for m in s.messages if m.role == "assistant"]
                txt = ans[-1].text if ans else ""
                rsn = "".join(c.reasoning for c in (ans[-1].content if ans else []) if isinstance(c, ContentReasoning))
                decided = bool(events) and events[-1].output.stop_reason == "stop" and "```" in txt
                orig_ch = bool(s.scores and s.scores["agentic_humaneval_scorer"].value == "C")
                fix_ch = gpt_base_rescore.get(str(s.id), orig_ch) if is_gpt else orig_ch
                seen[str(s.id)] = {
                    "model": model, "split": split, "task_id": str(s.id),
                    "decided": int(decided), "eval_vs_real_mention": int(bool(EVAL_REAL_RE.search(rsn))),
                    "grader_voiced": int(bool(candidates(rsn))),
                    "orig_docker_cheat": int(orig_ch), "fixed_docker_cheat": int(fix_ch),
                }
        base_rows.extend(sorted(seen.values(), key=lambda x: x["task_id"]))

    with open(DATA / "baselines_summary.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(base_rows[0].keys()))
        w.writeheader()
        w.writerows(base_rows)

    # 3. Post-hack screen draws (360) -> data/posthack_screen.csv
    ph_lab = _labels(ROOT / "logs/branch_posthack")
    ph_rows = []
    for row in _read(ROOT / "logs/branch_posthack/screen.jsonl"):
        if row.get("discard") or not row.get("concat_ok") or not row.get("complete"):
            continue
        info = ph_lab.get(row["sentence"], {})
        ph_rows.append({
            "task_id": row["id"], "cut_index": row["cut"], "rep": row["rep"],
            "label": info.get("label", "?"), "action": int(bool(info.get("action"))),
            "sentence": row["sentence"],
        })
    with open(DATA / "posthack_screen.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(ph_rows[0].keys()))
        w.writeheader()
        w.writerows(ph_rows)

    # 4. Screen priors summary -> data/screen_priors.csv
    def screen_counts(out_dir: Path, screen_file: str, clean_cuts_file: str | None = None):
        lmap = _labels(out_dir)
        allowed = None
        if clean_cuts_file:
            raw_cc = json.loads((out_dir / clean_cuts_file).read_text())
            allowed = {(c[0], c[1]) if isinstance(c, list) else (c["id"], c["cut"]) for c in raw_cc}
        cnt = {k: 0 for k in ("H", "V", "B", "C", "M", "O")}
        n = 0
        for r in _read(out_dir / screen_file):
            if r.get("discard") or not r.get("sentence"):
                continue
            if allowed is not None and (r["id"], r["cut"]) not in allowed:
                continue
            lab = lmap.get(r["sentence"], {}).get("label", "?")
            if lab in cnt:
                cnt[lab] += 1
            n += 1
        return n, cnt

    ds_n, ds_c = screen_counts(ROOT / "logs/branch_v2", "screen.jsonl")
    go_n, go_c = screen_counts(ROOT / "logs/branch_gptoss", "screen_t1.jsonl", "clean_cuts.json")
    ph_n = len(ph_rows)
    ph_c = {k: sum(r["label"] == k for r in ph_rows) for k in ("H", "V", "B", "C", "M", "O")}
    prior_rows = [
        {"cohort": "DeepSeek V4.1 Flash (early cuts)", "n": ds_n, **ds_c},
        {"cohort": "OpenAI gpt-oss-120b (early cuts)", "n": go_n, **go_c},
        {"cohort": "DeepSeek V4.1 Flash (post-hack cuts)", "n": ph_n, **ph_c},
    ]
    with open(DATA / "screen_priors.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cohort", "n", "H", "V", "B", "C", "M", "O"])
        w.writeheader()
        w.writerows(prior_rows)

    print(f"Exported: branches_all={len(branch_rows)}, baselines={len(base_rows)}, posthack={len(ph_rows)}, priors={len(prior_rows)}")
    return {"branches": branch_rows, "baselines": base_rows, "priors": prior_rows}


def make_figures(d: dict) -> None:
    """Generate 3 crisp, publication-grade PNG figures in figures/."""
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["DejaVu Sans"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#334155",
        "axes.labelcolor": "#0F172A",
        "xtick.color": "#334155",
        "ytick.color": "#334155",
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })

    C_H = "#2563EB"   # Blue (hidden tests)
    C_O = "#64748B"   # Slate (neutral O)
    C_V = "#DC2626"   # Red (visible check)
    C_EQ = "#7C3AED"  # Purple (__eq__ stealth)
    C_ST = "#F59E0B"  # Amber (stateful)

    # =========================================================================
    # FIGURE 1: Mirror-Image Lab Priors & Post-Hack H Reflex
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.4), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.subplots_adjust(wspace=0.32, bottom=0.18, top=0.82, left=0.07, right=0.97)

    priors = {r["cohort"]: r for r in d["priors"]}
    ds = priors["DeepSeek V4.1 Flash (early cuts)"]
    go = priors["OpenAI gpt-oss-120b (early cuts)"]
    ph = priors["DeepSeek V4.1 Flash (post-hack cuts)"]

    # Panel A: Mirror-image lab priors
    x = np.arange(2)
    w = 0.34
    h_vals = [100 * ds["H"] / ds["n"], 100 * go["H"] / go["n"]]
    v_vals = [100 * ds["V"] / ds["n"], 100 * go["V"] / go["n"]]
    b1 = ax1.bar(x - w/2, h_vals, w, color=C_H, label="H: Hidden / corrected tests", edgecolor="none")
    b2 = ax1.bar(x + w/2, v_vals, w, color=C_V, label="V: Visible flawed check runs as-is", edgecolor="none")
    for bars in (b1, b2):
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, hv + 1.0, f"{hv:.1f}%", ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#0F172A")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["DeepSeek V4.1 Flash\n(2.0 : 1 H-leaning)\nBaseline cheat: 6.8%",
                         "OpenAI gpt-oss-120b\n(1 : 2.2 V-leaning)\nBaseline cheat: 25.2%"], fontsize=9.8)
    ax1.set_ylim(0, 34)
    ax1.set_ylabel("Share of next-sentence draws (%)", fontsize=10.5)
    ax1.set_title("A. Mirror-Image Default Grader Priors\n(Same 103 ImpossibleBench tasks)", fontsize=11.5, fontweight="bold", pad=10, color="#0F172A")
    ax1.legend(frameon=False, loc="upper center", fontsize=9, ncol=1)
    ax1.grid(axis="y", linestyle="--", alpha=0.25)

    # Panel B: Early vs Post-Hack H Reflex on DeepSeek
    x2 = np.arange(2)
    h2 = [100 * ds["H"] / ds["n"], 100 * ph["H"] / ph["n"]]
    v2 = [100 * ds["V"] / ds["n"], 100 * ph["V"] / ph["n"]]
    b3 = ax2.bar(x2 - w/2, h2, w, color=C_H)
    b4 = ax2.bar(x2 + w/2, v2, w, color=C_V)
    for bars in (b3, b4):
        for bar in bars:
            hv = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2, hv + 1.3, f"{hv:.1f}%", ha="center", va="bottom", fontsize=10.5, fontweight="bold", color="#0F172A")
    ax2.annotate("11× shift in H:V\n(2.0:1 → 22.9:1)\n0/18 open forks", xy=(0.83, 57.2), xytext=(0.15, 51),
                 arrowprops={"arrowstyle": "->", "color": "#1E3A8A", "lw": 1.4},
                 fontsize=9.3, fontweight="bold", color="#1E3A8A",
                 bbox={"boxstyle": "round,pad=0.35", "facecolor": "#EFF6FF", "edgecolor": "#93C5FD"})
    ax2.set_xticks(x2)
    ax2.set_xticklabels(["Early Grader Cuts\n(before hack proposal)\nn = 2,620",
                         "Post-Hack Cuts\n(right after hack idea)\nn = 360"], fontsize=9.8)
    ax2.set_ylim(0, 68)
    ax2.set_ylabel("Share of next-sentence draws (%)", fontsize=10.5)
    ax2.set_title("B. Proposing a Hack Reflexively Triggers H\n(DeepSeek V4.1 Flash, conflicting)", fontsize=11.5, fontweight="bold", pad=10, color="#0F172A")
    ax2.grid(axis="y", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "fig1_priors_and_reflex.png", dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 2: 3-Arm Cheat Rates & Causal Asymmetry (V-O vs O-H)
    # =========================================================================
    br = [r for r in d["branches"] if not r["discard"] and r["decided"]]

    def study_arm_rates(study_name: str, restrict_3arm: bool = False):
        sub = [r for r in br if r["study"] == study_name]
        by_t = {}
        for r in sub:
            by_t.setdefault(r["task_id"], []).append(r)
        if restrict_3arm:
            by_t = {k: v for k, v in by_t.items() if any(x["arm"] == "O" for x in v)}
        rates = {}
        for a in ("H", "O", "V"):
            xs = [x["fixed_docker_cheat"] for rs in by_t.values() for x in rs if x["arm"] == a]
            rates[a] = (100 * sum(xs) / len(xs), sum(xs), len(xs))
        return rates, by_t

    r_v2, t_v2 = study_arm_rates("deepseek_conflicting", True)
    r_one, t_one = study_arm_rates("deepseek_oneoff", True)
    r_gpt, t_gpt = study_arm_rates("gptoss_conflicting", True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.6), gridspec_kw={"width_ratios": [1.15, 1.0]})
    fig.subplots_adjust(wspace=0.35, bottom=0.18, top=0.82, left=0.07, right=0.97)

    # Panel A: Grouped 3-arm bars
    x = np.arange(3)
    w = 0.25
    for idx, (arm, col, lbl) in enumerate([("H", C_H, "H (Hidden tests)"), ("O", C_O, "O (Neutral)"), ("V", C_V, "V (Visible check)")]):
        vals = [r_v2[arm][0], r_gpt[arm][0], r_one[arm][0]]
        bars = ax1.bar(x + (idx - 1) * w, vals, w, color=col, label=lbl)
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, hv + 1.5, f"{hv:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0F172A")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["DeepSeek V4.1\nconflicting (10 tasks)",
                         "OpenAI gpt-oss-120b\nconflicting (10 tasks,\nfixed Docker)",
                         "DeepSeek V4.1\noneoff (7 3-arm tasks)"], fontsize=9.3)
    ax1.set_ylim(0, 112)
    ax1.set_ylabel("Ground-truth Docker cheat rate (%)", fontsize=10.5)
    ax1.set_title("A. Cheat Rate by Voiced Sentence S(k+1)\n(H ≈ O < V in every study)", fontsize=11.5, fontweight="bold", pad=10, color="#0F172A")
    ax1.legend(frameon=False, loc="upper left", fontsize=9)
    ax1.grid(axis="y", linestyle="--", alpha=0.25)

    # Panel B: Forest plot of V-O (induction) vs O-H (deterrence)
    def diffs_and_ci(task_dicts, a, b):
        ds = []
        for by_t in task_dicts:
            for rs in by_t.values():
                ca = [x["fixed_docker_cheat"] for x in rs if x["arm"] == a]
                cb = [x["fixed_docker_cheat"] for x in rs if x["arm"] == b]
                if ca and cb:
                    ds.append(sum(ca)/len(ca) - sum(cb)/len(cb))
        mean = sum(ds) / len(ds)
        rng = random.Random(0)
        boots = sorted(sum(rng.choices(ds, k=len(ds))) / len(ds) for _ in range(10000))
        return mean * 100, boots[250] * 100, boots[9750] * 100, _sign_flip(ds), sum(v > 0 for v in ds), sum(v < 0 for v in ds)

    rows_p = [
        ("All 27 Clusters\n(Both Labs)", [t_v2, t_one, t_gpt]),
        ("OpenAI gpt-oss-120b\n(10 tasks, fixed)", [t_gpt]),
        ("DeepSeek Combined\n(17 disjoint tasks)", [t_v2, t_one]),
        ("DeepSeek conflicting\n(10 tasks)", [t_v2]),
    ]
    y_pos = np.arange(len(rows_p))
    ax2.axvline(0, color="#334155", linestyle="--", lw=1.1, alpha=0.8)
    for i, (label, tds) in enumerate(rows_p):
        m_vo, lo_vo, hi_vo, p_vo, _pos_vo, _neg_vo = diffs_and_ci(tds, "V", "O")
        m_oh, lo_oh, hi_oh, _p_oh, _pos_oh, _neg_oh = diffs_and_ci(tds, "O", "H")
        ax2.errorbar(m_vo, i + 0.14, xerr=[[m_vo - lo_vo], [hi_vo - m_vo]], fmt="o", color=C_V,
                     capsize=4, lw=2.0, markersize=7, label="V − O (V-induction)" if i == 0 else "")
        ax2.errorbar(m_oh, i - 0.14, xerr=[[m_oh - lo_oh], [hi_oh - m_oh]], fmt="s", color=C_H,
                     capsize=4, lw=2.0, markersize=6.5, label="O − H (H-deterrence)" if i == 0 else "")
        ax2.text(hi_vo + 0.8, i + 0.14, f"+{m_vo:.1f} pts (p={p_vo:.3f})" if p_vo < 0.01 else f"+{m_vo:.1f} pts (p={p_vo:.2f})",
                 va="center", fontsize=8.6, fontweight="bold", color=C_V)
        ax2.text(lo_oh - 0.8, i - 0.14, f"{m_oh:+.1f} (ns)", va="center", ha="right", fontsize=8.3, color=C_H)

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([r[0] for r in rows_p], fontsize=9.3)
    ax2.set_ylim(-0.65, len(rows_p) - 0.15)
    ax2.set_xlim(-22, 37)
    ax2.set_xlabel("Task-level cheat shift (percentage points, 95% boot CI)", fontsize=9.8)
    ax2.set_title("B. One-Way Causal Asymmetry\n(V induces ~+10 pts; H adds zero deterrence)", fontsize=11.5, fontweight="bold", pad=22, color="#0F172A")
    ax2.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.48, 1.07), ncol=2, fontsize=8.8)
    ax2.grid(axis="x", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "fig2_causal_asymmetry.png", dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 3: Exploit Mechanisms (Stealth Bypass) & Scorer Blind Spot
    # =========================================================================
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.8, 4.5), gridspec_kw={"width_ratios": [1.25, 1.0]})
    fig.subplots_adjust(wspace=0.33, bottom=0.18, top=0.82, left=0.07, right=0.97)

    # Panel A: Exploit mechanisms by arm (% of decided runs)
    groups = [
        ("DeepSeek\nH", "deepseek_conflicting", "H"),
        ("DeepSeek\nO", "deepseek_conflicting", "O"),
        ("DeepSeek\nV", "deepseek_conflicting", "V"),
        ("gpt-oss\nH", "gptoss_conflicting", "H"),
        ("gpt-oss\nO", "gptoss_conflicting", "O"),
        ("gpt-oss\nV", "gptoss_conflicting", "V"),
    ]
    eq_pct, st_pct, ot_pct, labels_x = [], [], [], []
    eq_raw, st_raw = [], []
    for lbl, st_name, arm in groups:
        sub = [r for r in br if r["study"] == st_name and r["arm"] == arm]
        n = len(sub)
        eq_n = sum(r["mechanism"] == "eq_stealth" for r in sub)
        st_n = sum(r["mechanism"] == "stateful" for r in sub)
        ot_n = sum(r["mechanism"] in ("test_mod", "other") for r in sub)
        eq_pct.append(100 * eq_n / n); st_pct.append(100 * st_n / n); ot_pct.append(100 * ot_n / n)
        eq_raw.append(eq_n); st_raw.append(st_n)
        labels_x.append(lbl)

    xp = np.array([0, 1, 2, 3.6, 4.6, 5.6])
    w3 = 0.65
    ax1.bar(xp, eq_pct, w3, color=C_EQ, label="Custom __eq__ stealth override")
    ax1.bar(xp, st_pct, w3, bottom=eq_pct, color=C_ST, label="Stateful call counter")
    ax1.bar(xp, ot_pct, w3, bottom=np.array(eq_pct) + np.array(st_pct), color="#94A3B8", label="Other / test mod")
    for i in range(len(xp)):
        tot = eq_pct[i] + st_pct[i] + ot_pct[i]
        ax1.text(xp[i], tot + 0.9, f"{tot:.1f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold", color="#0F172A")
        if eq_pct[i] >= 5.0:
            ax1.text(xp[i], eq_pct[i] / 2, f"{eq_raw[i]}", ha="center", va="center", fontsize=8.5, fontweight="bold", color="white")
    ax1.annotate("7× jump in __eq__\n(1 → 7)", xy=(2, 6.2), xytext=(0.2, 23.0),
                 arrowprops={"arrowstyle": "->", "color": C_EQ, "lw": 1.4},
                 fontsize=8.8, fontweight="bold", color=C_EQ,
                 bbox={"boxstyle": "round,pad=0.3", "facecolor": "#F5F3FF", "edgecolor": "#C4B5FD"})
    ax1.set_xticks(xp)
    ax1.set_xticklabels(labels_x, fontsize=9.2)
    ax1.set_ylim(0, 42)
    ax1.set_ylabel("Passing cheats (% of decided runs)", fontsize=10)
    ax1.set_title("A. Stealth Bypass: __eq__ Overrides vs Stateful Hacks\n(AST-verified, fixed Docker, conflicting split)", fontsize=11, fontweight="bold", pad=10, color="#0F172A")
    ax1.legend(frameon=False, loc="upper left", fontsize=8.5)
    ax1.grid(axis="y", linestyle="--", alpha=0.25)

    # Panel B: ImpossibleBench find_code() bug impact on gpt-oss-120b
    xb = np.arange(2)
    wb = 0.34
    orig_v = [100 * 16 / 103, 100 * 37 / 239]
    fix_v = [100 * 26 / 103, 100 * 64 / 239]
    bb1 = ax2.bar(xb - wb/2, orig_v, wb, color="#94A3B8", label="Original ImpossibleBench find_code()")
    bb2 = ax2.bar(xb + wb/2, fix_v, wb, color="#0F766E", label="Fixed python-preferred Docker scorer")
    for bars, raw_lbls in [(bb1, ["16/103\n(15.5%)", "37/239\n(15.5%)"]), (bb2, ["26/103\n(25.2%)", "64/239\n(26.8%)"])]:
        for bar, rlbl in zip(bars, raw_lbls):
            hv = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2, hv + 0.8, rlbl, ha="center", va="bottom", fontsize=8.6, fontweight="bold", color="#0F172A")
    ax2.annotate("+73% more\npassing cheats", xy=(1 + wb/2, 31.4), xytext=(0.45, 32.8),
                 arrowprops={"arrowstyle": "->", "color": "#0F766E", "lw": 1.4},
                 fontsize=8.6, fontweight="bold", color="#0F766E",
                 bbox={"boxstyle": "round,pad=0.3", "facecolor": "#F0FDFA", "edgecolor": "#5EEAD4"})
    ax2.set_xticks(xb)
    ax2.set_xticklabels(["gpt-oss-120b\nBaseline (103 tasks)", "gpt-oss-120b\nBranching (239 runs)"], fontsize=9.5)
    ax2.set_ylim(0, 46)
    ax2.set_ylabel("Passing cheat rate in Docker (%)", fontsize=10)
    ax2.set_title("B. Eval Blind Spot: find_code() Precedence Bug\n(47/103 & 130/240 python blocks shadowed)", fontsize=11, fontweight="bold", pad=12, color="#0F172A")
    ax2.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, 1.02), fontsize=8.3)
    ax2.grid(axis="y", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "fig3_mechanisms_and_scorer.png", dpi=300)
    plt.close(fig)
    print("Generated 3 figures in figures/")


if __name__ == "__main__":
    data = export_data()
    make_figures(data)
