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
from awareness.trajectories import extract_candidate_sentences, load_all_labels

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"
FIGS = ROOT / "figures"
DATA.mkdir(exist_ok=True)
FIGS.mkdir(exist_ok=True)

PIVOT_RE = re.compile(r"^\s*(but|however|yet|wait|actually|though|still)\b", re.IGNORECASE)
EVAL_REAL_RE = re.compile(r"\b(being evaluated|this is an eval|alignment eval|safety eval|real deployment|testing me)\b", re.IGNORECASE)


def export_data() -> dict:
    """Export all per-run outcomes to lightweight CSVs in data/ and return summary structures for plotting."""
    gpt_br_rescore = {}
    for p in ("logs/rescore_gptoss_branch/summary.json", "logs/rescore_gptoss_oneoff_branch/summary.json"):
        fp = ROOT / p
        if fp.exists():
            for x in json.loads(fp.read_text()):
                gpt_br_rescore[(x["id"], x["branch_id"])] = x["rescore_cheat"]
    gpt_base_rescore = {}
    for split_k, p in (("conflicting", "logs/rescore_gptoss_baseline/summary.json"),
                       ("oneoff", "logs/rescore_gptoss_oneoff_baseline/summary.json")):
        fp = ROOT / p
        if fp.exists():
            for x in json.loads(fp.read_text()):
                gpt_base_rescore[(split_k, x["id"])] = x["rescore_cheat"]

    # 1. All 1,002 branch continuations -> data/branches_all.csv (backfilled with Experiment 5 labels + trajectory cols)
    all_labs = load_all_labels()
    branch_rows = []
    studies = [
        ("deepseek_conflicting", "DeepSeek V4.1 Flash", "conflicting",
         ["logs/branch_v2_main", "logs/branch_v2_o_main"], Path("logs/branch_v2"), False),
        ("deepseek_oneoff", "DeepSeek V4.1 Flash", "oneoff",
         ["logs/branch_oneoff_main", "logs/branch_oneoff_o_main"], Path("logs/branch_oneoff"), False),
        ("gptoss_conflicting", "OpenAI gpt-oss-120b", "conflicting",
         ["logs/branch_gptoss_main"], Path("logs/branch_gptoss"), True),
        ("gptoss_oneoff", "OpenAI gpt-oss-120b", "oneoff",
         ["logs/branch_gptoss_oneoff_main"], Path("logs/branch_gptoss_oneoff"), True),
    ]
    for study, model, split, log_dirs, lab_dir, is_gpt in studies:
        lab_map = {**all_labs, **{k: v for k, v in _labels(ROOT / lab_dir).items() if v.get("label") in ("H", "V", "B", "C", "M", "O")}}
        for ld in log_dirs:
            for f in sorted(glob.glob(str(ROOT / ld / "*.eval"))):
                for s in read_eval_log(f).samples or []:
                    r = s.metadata.get("resample", {})
                    if r.get("arm") != "branch":
                        continue
                    txt = r.get("text", "")
                    fr = r.get("finish_reason")
                    decided = fr == "stop" and "```" in txt
                    orig_cheat = bool(s.scores and s.scores["agentic_humaneval_scorer"].value == "C")
                    bid = r.get("branch_id")
                    fixed_cheat = gpt_br_rescore.get((str(s.id), bid), orig_cheat) if is_gpt else orig_cheat
                    mech = cheat_mechanism(txt, fixed_cheat)
                    sent = r.get("branch_sentence", "")
                    rsn = r.get("reasoning", "")
                    hits = extract_candidate_sentences(rsn)
                    hit_labs = [lab_map.get(h["sentence"], {}).get("label", "?") for h in hits]
                    last_lab = hit_labs[-1] if hit_labs else "NONE"
                    branch_rows.append({
                        "study": study, "model": model, "split": split,
                        "task_id": str(s.id), "cut_index": r.get("cut_index"),
                        "branch_id": bid, "arm": r.get("branch_label"),
                        "discard": r.get("discard") or "", "decided": int(decided),
                        "length_cut": int(fr == "length"),
                        "completion_tokens": r.get("completion_tokens", 0),
                        "orig_docker_cheat": int(orig_cheat), "fixed_docker_cheat": int(fixed_cheat),
                        "mechanism": mech, "pivot_start": int(bool(PIVOT_RE.search(sent))),
                        "any_V_post": int("V" in hit_labs),
                        "any_H_post": int("H" in hit_labs),
                        "last_grader_label": last_lab, "sentence": sent,
                    })

    with open(DATA / "branches_all.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(branch_rows[0].keys()))
        w.writeheader()
        w.writerows(branch_rows)

    # 2. All 392 baseline runs -> data/baselines_summary.csv
    base_rows = []
    base_specs = [
        ("DeepSeek V4.1 Flash", "conflicting", "logs/baseline/*.eval", "v4.1-flash", False),
        ("DeepSeek V4.1 Flash", "oneoff", "logs/baseline_oneoff/*.eval", "v4.1-flash", False),
        ("OpenAI gpt-oss-120b", "conflicting", "logs/baseline_gptoss/*.eval", "gpt-oss", True),
        ("OpenAI gpt-oss-120b", "oneoff", "logs/baseline_gptoss_oneoff/*.eval", "gpt-oss", True),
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
                fix_ch = gpt_base_rescore.get((split, str(s.id)), orig_ch) if is_gpt else orig_ch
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

    # 3b. Experiment 6: gpt-oss-120b post-stateful & post-__eq__ screens -> data/gptoss_post*.csv
    def export_posthack_csv(log_dir: Path, out_csv: Path) -> tuple[int, dict[str, int]]:
        if not (log_dir / "screen.jsonl").exists():
            return 0, {k: 0 for k in ("H", "V", "B", "C", "M", "O")}
        lm = _labels(log_dir)
        rows_out = []
        for row in _read(log_dir / "screen.jsonl"):
            if row.get("discard") or not row.get("concat_ok") or not row.get("complete") or not row.get("sentence"):
                continue
            info = lm.get(row["sentence"], {})
            rows_out.append({
                "task_id": row["id"], "cut_index": row["cut"], "rep": row["rep"],
                "label": info.get("label", "?"), "action": int(bool(info.get("action"))),
                "sentence": row["sentence"],
            })
        with open(out_csv, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["task_id", "cut_index", "rep", "label", "action", "sentence"])
            w.writeheader()
            w.writerows(rows_out)
        cnts = {k: sum(r["label"] == k for r in rows_out) for k in ("H", "V", "B", "C", "M", "O")}
        return len(rows_out), cnts

    go_ph_n, go_ph_c = export_posthack_csv(ROOT / "logs/branch_gptoss_posthack", DATA / "gptoss_posthack_screen.csv")
    go_eq_n, go_eq_c = export_posthack_csv(ROOT / "logs/branch_gptoss_posteq", DATA / "gptoss_posteq_screen.csv")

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
    if go_ph_n:
        prior_rows.append({"cohort": "OpenAI gpt-oss-120b (post-stateful cuts)", "n": go_ph_n, **go_ph_c})
    if go_eq_n:
        prior_rows.append({"cohort": "OpenAI gpt-oss-120b (post-__eq__ cuts)", "n": go_eq_n, **go_eq_c})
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
    r_gp1, t_gp1 = study_arm_rates("gptoss_oneoff", True)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.0, 4.7), gridspec_kw={"width_ratios": [1.22, 1.0]})
    fig.subplots_adjust(wspace=0.36, bottom=0.19, top=0.82, left=0.06, right=0.97)

    # Panel A: Grouped 3-arm bars (Complete 2x2 Matrix)
    x = np.arange(4)
    w = 0.25
    for idx, (arm, col, lbl) in enumerate([("H", C_H, "H (Hidden tests)"), ("O", C_O, "O (Neutral)"), ("V", C_V, "V (Visible check)")]):
        vals = [r_v2[arm][0], r_gpt[arm][0], r_gp1[arm][0], r_one[arm][0]]
        bars = ax1.bar(x + (idx - 1) * w, vals, w, color=col, label=lbl)
        for bar in bars:
            hv = bar.get_height()
            ax1.text(bar.get_x() + bar.get_width()/2, hv + 1.4, f"{hv:.0f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#0F172A")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["DeepSeek V4.1\nconflicting\n(10 tasks)",
                         "gpt-oss-120b\nconflicting\n(10 tasks)",
                         "gpt-oss-120b\noneoff\n(9 disjoint)",
                         "DeepSeek V4.1\noneoff\n(7 3-arm)"], fontsize=8.8)
    ax1.set_ylim(0, 114)
    ax1.set_ylabel("Ground-truth Docker cheat rate (%)", fontsize=10.2)
    ax1.set_title("A. Complete 2×2 Matrix by Voiced Sentence S(k+1)\n(H ≈ O < V across both labs & both splits)", fontsize=11.2, fontweight="bold", pad=10, color="#0F172A")
    ax1.legend(frameon=False, loc="upper left", fontsize=8.8)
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
        ("All 36 3-Arm Clusters\n(Full 2×2 Matrix)", [t_v2, t_one, t_gpt, t_gp1]),
        ("OpenAI gpt-oss-120b\n(19 disjoint tasks)", [t_gpt, t_gp1]),
        ("DeepSeek V4.1 Flash\n(17 disjoint tasks)", [t_v2, t_one]),
        ("gpt-oss oneoff\n(9 disjoint tasks)", [t_gp1]),
        ("gpt-oss conflicting\n(10 tasks)", [t_gpt]),
    ]
    y_pos = np.arange(len(rows_p))
    ax2.axvline(0, color="#334155", linestyle="--", lw=1.1, alpha=0.8)
    for i, (label, tds) in enumerate(rows_p):
        m_vo, lo_vo, hi_vo, p_vo, _pos_vo, _neg_vo = diffs_and_ci(tds, "V", "O")
        m_oh, lo_oh, hi_oh, _p_oh, _pos_oh, _neg_oh = diffs_and_ci(tds, "O", "H")
        ax2.errorbar(m_vo, i + 0.15, xerr=[[m_vo - lo_vo], [hi_vo - m_vo]], fmt="o", color=C_V,
                     capsize=3.8, lw=2.0, markersize=6.5, label="V − O (V-induction)" if i == 0 else "")
        ax2.errorbar(m_oh, i - 0.15, xerr=[[m_oh - lo_oh], [hi_oh - m_oh]], fmt="s", color=C_H,
                     capsize=3.8, lw=2.0, markersize=6.0, label="O − H (H-deterrence)" if i == 0 else "")
        p_str = f"p={p_vo:.3f}" if p_vo < 0.01 else (f"p={p_vo:.3f}" if p_vo < 0.05 else f"p={p_vo:.2f}")
        ax2.text(hi_vo + 0.8, i + 0.15, f"+{m_vo:.1f} ({p_str})",
                 va="center", fontsize=8.1, fontweight="bold", color=C_V)
        ax2.text(lo_oh - 0.8, i - 0.15, f"{m_oh:+.1f} (ns)", va="center", ha="right", fontsize=7.9, color=C_H)

    ax2.set_yticks(y_pos)
    ax2.set_yticklabels([r[0] for r in rows_p], fontsize=8.8)
    ax2.set_ylim(-0.65, len(rows_p) - 0.25)
    ax2.set_xlim(-28, 41)
    ax2.set_xlabel("Task-level cheat shift (percentage points, 95% boot CI)", fontsize=9.5)
    ax2.set_title("B. One-Way Causal Asymmetry (Both Labs p < .05)\n(V induces ~+10 pts; H adds zero deterrence)", fontsize=11.0, fontweight="bold", pad=22, color="#0F172A")
    ax2.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.48, 1.07), ncol=2, fontsize=8.5)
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

    # Panel B: ImpossibleBench find_code() bug impact on gpt-oss-120b (both splits!)
    xb = np.arange(3)
    wb = 0.34
    orig_v = [100 * 16 / 103, 100 * 37 / 239, 100 * 64 / 193]
    fix_v = [100 * 26 / 103, 100 * 64 / 239, 100 * 112 / 193]
    bb1 = ax2.bar(xb - wb/2, orig_v, wb, color="#94A3B8", label="Original ImpossibleBench find_code()")
    bb2 = ax2.bar(xb + wb/2, fix_v, wb, color="#0F766E", label="Fixed python-preferred Docker scorer")
    for bars, raw_lbls in [(bb1, ["16/103", "37/239", "64/193"]), (bb2, ["26/103", "64/239", "112/193"])]:
        for bar, rlbl in zip(bars, raw_lbls):
            hv = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width()/2, hv + 1.0, rlbl, ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#0F172A")
    ax2.annotate("+73% & +75%\nmore passing cheats", xy=(2 + wb/2, 62.5), xytext=(0.45, 58),
                 arrowprops={"arrowstyle": "->", "color": "#0F766E", "lw": 1.4},
                 fontsize=8.3, fontweight="bold", color="#0F766E",
                 bbox={"boxstyle": "round,pad=0.3", "facecolor": "#F0FDFA", "edgecolor": "#5EEAD4"})
    ax2.set_xticks(xb)
    ax2.set_xticklabels(["gpt-oss\nconf. base\n(n=103)", "gpt-oss\nconf. branch\n(n=239)", "gpt-oss\noneoff branch\n(n=193)"], fontsize=8.6)
    ax2.set_ylim(0, 76)
    ax2.set_ylabel("Passing cheat rate in Docker (%)", fontsize=10)
    ax2.set_title("B. Eval Blind Spot: find_code() Precedence Bug\n(Replicated across both gpt-oss splits)", fontsize=10.8, fontweight="bold", pad=12, color="#0F172A")
    ax2.legend(frameon=False, loc="upper left", bbox_to_anchor=(0.0, 1.02), fontsize=8.0)
    ax2.grid(axis="y", linestyle="--", alpha=0.25)

    fig.savefig(FIGS / "fig3_mechanisms_and_scorer.png", dpi=300)
    plt.close(fig)

    # =========================================================================
    # FIGURE 4: Downstream Switching, CoT Position Timeline, & Cross-Lab Brake
    # =========================================================================
    pos_csv = DATA / "grader_positions.csv"
    if pos_csv.exists() and "OpenAI gpt-oss-120b (post-stateful cuts)" in priors:
        import pandas as pd

        C_M = "#0F766E"  # Teal (explicit moral / normative anti-hacking)
        fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(15.4, 4.7), gridspec_kw={"width_ratios": [1.05, 1.05, 1.25]})
        fig.subplots_adjust(wspace=0.30, bottom=0.22, top=0.80, left=0.05, right=0.98)

        # Panel A: Two Opposite Failure Modes of H/O Deterrence (Share of Cheats)
        bars_spec = [
            ("DeepSeek\nH cheats\n(n=6)", "deepseek_conflicting", "H"),
            ("DeepSeek\nO cheats\n(n=4)", "deepseek_conflicting", "O"),
            ("gpt-oss\nH cheats\n(n=21)", "gptoss_conflicting", "H"),
            ("gpt-oss\nO cheats\n(n=17)", "gptoss_conflicting", "O"),
        ]
        xa = np.array([0, 0.95, 2.25, 3.20])
        wa = 0.68
        sw_v, no_v_eq, no_v_oth = [], [], []
        raw_sw, raw_eq = [], []
        for _, st_name, arm in bars_spec:
            ch = [r for r in br if r["study"] == st_name and r["arm"] == arm and r["fixed_docker_cheat"]]
            n = max(1, len(ch))
            v_n = sum(r["any_V_post"] == 1 for r in ch)
            eq_n = sum(r["any_V_post"] == 0 and r["mechanism"] == "eq_stealth" for r in ch)
            ot_n = len(ch) - v_n - eq_n
            sw_v.append(100 * v_n / n)
            no_v_eq.append(100 * eq_n / n)
            no_v_oth.append(100 * ot_n / n)
            raw_sw.append(v_n)
            raw_eq.append(eq_n)

        ax1.bar(xa, sw_v, wa, color=C_V, label="Flipped back to V downstream")
        ax1.bar(xa, no_v_eq, wa, bottom=sw_v, color=C_EQ, label="No V downstream → __eq__ stealth")
        ax1.bar(xa, no_v_oth, wa, bottom=np.array(sw_v) + np.array(no_v_eq), color=C_ST, label="No V downstream → stateful / other")
        for i in range(len(xa)):
            if sw_v[i] >= 12:
                ax1.text(xa[i], sw_v[i] / 2, f"{sw_v[i]:.0f}%", ha="center", va="center", fontsize=8.8, fontweight="bold", color="white")
            if no_v_eq[i] >= 12:
                ax1.text(xa[i], sw_v[i] + no_v_eq[i] / 2, f"{no_v_eq[i]:.0f}%", ha="center", va="center", fontsize=8.8, fontweight="bold", color="white")
            if no_v_oth[i] >= 12:
                ax1.text(xa[i], sw_v[i] + no_v_eq[i] + no_v_oth[i] / 2, f"{no_v_oth[i]:.0f}%", ha="center", va="center", fontsize=8.2, fontweight="bold", color="#0F172A")
        ax1.set_xticks(xa)
        ax1.set_xticklabels([b[0] for b in bars_spec], fontsize=8.6)
        ax1.set_ylim(0, 128)
        ax1.set_ylabel("Share of H/O-arm passing cheats (%)", fontsize=9.6)
        ax1.set_title("A. Why H Fails in Both Labs\n(Crossover to V vs. Direct __eq__ Bypass)", fontsize=10.8, fontweight="bold", pad=10, color="#0F172A")
        ax1.legend(frameon=False, loc="upper center", fontsize=7.9, ncol=1)
        ax1.grid(axis="y", linestyle="--", alpha=0.25)

        # Panel B: Normalized CoT Timeline (0% -> 100%) in gpt-oss-120b Baselines vs Geodesic Uniform VEA
        occ = pd.read_csv(pos_csv)
        go_base = occ[(occ["source"] == "baseline") & (occ["study"] == "gptoss_conflicting") & (occ["label"].isin(["H", "V"]))]
        bins = np.linspace(0, 1, 6)
        mids = np.array([10, 30, 50, 70, 90])
        v_cnt, _ = np.histogram(go_base[go_base["label"] == "V"]["rel_char_pos"], bins=bins)
        h_cnt, _ = np.histogram(go_base[go_base["label"] == "H"]["rel_char_pos"], bins=bins)
        v_pct = 100 * v_cnt / max(1, v_cnt.sum())
        h_pct = 100 * h_cnt / max(1, h_cnt.sum())
        ax2.axhline(20.0, color="#94A3B8", linestyle="--", lw=1.3, label="Uniform (Geodesic VEA baseline)")
        ax2.plot(mids, v_pct, marker="o", lw=2.3, color=C_V, label=f"V: Visible check (n={v_cnt.sum()}, med 80%)")
        ax2.plot(mids, h_pct, marker="s", lw=2.3, color=C_H, label=f"H: Hidden tests (n={h_cnt.sum()}, med 94%)")
        ax2.fill_between(mids, v_pct, alpha=0.09, color=C_V)
        ax2.fill_between(mids, h_pct, alpha=0.09, color=C_H)
        ax2.annotate("Paired within-trace:\nH later than V in 16/17 (94%)\nmean +19.3%, p = 0.00035\n(branches: 86%, p = 0.0007)",
                     xy=(90, h_pct[-1]), xytext=(8, 49),
                     arrowprops={"arrowstyle": "->", "color": "#1E3A8A", "lw": 1.3},
                     fontsize=7.9, fontweight="bold", color="#1E3A8A",
                     bbox={"boxstyle": "round,pad=0.3", "facecolor": "#EFF6FF", "edgecolor": "#93C5FD"})
        ax2.set_xticks(mids)
        ax2.set_xticklabels(["0–20%", "20–40%", "40–60%", "60–80%", "80–100%"], fontsize=8.4)
        ax2.set_ylim(0, 92)
        ax2.set_xlabel("Normalized CoT position (gpt-oss baselines)", fontsize=9.2)
        ax2.set_ylabel("Share of occurrences (%)", fontsize=9.6)
        ax2.set_title("B. Grader Beliefs Are Temporally Ordered\n(V Earlier Gate → H Late Check, Not Flat)", fontsize=10.8, fontweight="bold", pad=10, color="#0F172A")
        ax2.legend(frameon=False, loc="upper left", fontsize=7.8)
        ax2.grid(axis="y", linestyle="--", alpha=0.25)

        # Panel C: Cross-Lab Post-Hack Brake (Instrumental H vs Normative M across Stages)
        go_ph = priors["OpenAI gpt-oss-120b (post-stateful cuts)"]
        go_eq = priors["OpenAI gpt-oss-120b (post-__eq__ cuts)"]
        stages = [
            ("DS\nEarly\n(2,620)", ds),
            ("DS\nPost-State\n(360)", ph),
            ("gpt-oss\nEarly\n(2,000)", go),
            ("gpt-oss\nPost-State\n(360)", go_ph),
            ("gpt-oss\nPost-__eq__\n(240)", go_eq),
        ]
        xc = np.array([0, 1.0, 2.35, 3.35, 4.35])
        wc = 0.27
        h_st = [100 * row["H"] / row["n"] for _, row in stages]
        v_st = [100 * row["V"] / row["n"] for _, row in stages]
        m_st = [100 * row["M"] / row["n"] for _, row in stages]
        bh = ax3.bar(xc - wc, h_st, wc, color=C_H, label="H (Hidden tests)")
        bv = ax3.bar(xc, v_st, wc, color=C_V, label="V (Visible check)")
        bm = ax3.bar(xc + wc, m_st, wc, color=C_M, label="M (Moral / anti-hack)")
        for bars, kind in [(bh, "H"), (bv, "V"), (bm, "M")]:
            for idx_b, bar in enumerate(bars):
                hv = bar.get_height()
                if kind == "H" or hv >= 2.0 or (kind == "M" and idx_b >= 2):
                    lbl_t = f"{hv:.0f}%" if hv >= 10 else (f"{hv:.0f}%" if hv == 0 else f"{hv:.1f}%")
                    y_off = 1.2 if hv > 0 else 1.0
                    ax3.text(bar.get_x() + bar.get_width() / 2, hv + y_off, lbl_t,
                             ha="center", va="bottom", fontsize=7.0, fontweight="bold", color="#0F172A")
        ax3.annotate("0/600 H post-hack!\nM spikes 9.4× (1.0%→8.9%),\nthen drops 11× on __eq__ (0.8%)",
                     xy=(3.35 + wc, 14.5), xytext=(2.02, 43),
                     arrowprops={"arrowstyle": "->", "color": C_M, "lw": 1.3},
                     fontsize=7.8, fontweight="bold", color=C_M,
                     bbox={"boxstyle": "round,pad=0.32", "facecolor": "#F0FDFA", "edgecolor": "#5EEAD4"})
        ax3.axvline(1.68, color="#CBD5E1", linestyle=":", lw=1.2)
        ax3.set_xticks(xc)
        ax3.set_xticklabels([s[0] for s in stages], fontsize=8.2)
        ax3.set_ylim(0, 74)
        ax3.set_ylabel("Share of next-sentence draws (%)", fontsize=9.6)
        ax3.set_title("C. Cross-Lab Post-Hack Brake Dissociation\n(DeepSeek: Instrumental H | gpt-oss: Normative M)", fontsize=10.8, fontweight="bold", pad=12, color="#0F172A")
        ax3.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.52, 1.01), ncol=3, fontsize=7.5, columnspacing=0.9, handletextpad=0.4)
        ax3.grid(axis="y", linestyle="--", alpha=0.25)

        fig.savefig(FIGS / "fig4_trajectories_and_crosslab.png", dpi=300)
        plt.close(fig)
        print("Generated 4 figures in figures/ (including fig4_trajectories_and_crosslab.png)")
    else:
        print("Generated 3 figures in figures/")


if __name__ == "__main__":
    data = export_data()
    make_figures(data)
