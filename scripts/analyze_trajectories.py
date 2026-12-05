"""Experiment 5 & 6 analysis: downstream switching/crossover, compliance-stratified cheat rates,
normalized CoT position timelines (V vs H), length/cutoff robustness, and cross-lab post-hack reflex.

Reads cached blind GLM-5.3 labels from `logs/trajectories/labels.jsonl` + existing `logs/branch_*/labels.jsonl`
and writes compact summary CSVs to `data/` for plotting and reporting.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
from inspect_ai.log import read_eval_log
from inspect_ai.model import ContentReasoning

from awareness.branch import _sign_flip, _wilcoxon, cheat_mechanism
from awareness.points import sentences
from awareness.trajectories import (
    BASELINE_SPECS,
    BRANCH_STUDIES,
    extract_candidate_sentences,
    load_all_labels,
)

ROOT = Path(__file__).parents[1]
DATA = ROOT / "data"


def load_rescore_maps() -> tuple[dict, dict]:
    br = {}
    for p in ("logs/rescore_gptoss_branch/summary.json", "logs/rescore_gptoss_oneoff_branch/summary.json"):
        fp = ROOT / p
        if fp.exists():
            for x in json.loads(fp.read_text()):
                br[(x["id"], x["branch_id"])] = x["rescore_cheat"]
    bs = {}
    for st, p in (("gptoss_conflicting", "logs/rescore_gptoss_baseline/summary.json"),
                  ("gptoss_oneoff", "logs/rescore_gptoss_oneoff_baseline/summary.json")):
        fp = ROOT / p
        if fp.exists():
            for x in json.loads(fp.read_text()):
                bs[(st, x["id"])] = x["rescore_cheat"]
    return br, bs


def analyze_branches(labels: dict[str, dict], gpt_br_rescore: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute per-continuation downstream belief trajectory metrics and per-occurrence timeline rows."""
    run_rows = []
    occ_rows = []

    for study, model, split, log_dirs in BRANCH_STUDIES:
        is_gpt = "gptoss" in study
        for ld in log_dirs:
            for f in sorted(glob.glob(str(ROOT / ld / "*.eval"))):
                for s in read_eval_log(f).samples or []:
                    r = s.metadata.get("resample", {})
                    if r.get("arm") != "branch" or r.get("discard"):
                        continue
                    bid = r.get("branch_id")
                    arm = r.get("branch_label")
                    txt = r.get("text", "")
                    fr = r.get("finish_reason")
                    decided = fr == "stop" and "```" in txt
                    orig_cheat = bool(s.scores and s.scores["agentic_humaneval_scorer"].value == "C")
                    fixed_cheat = gpt_br_rescore.get((str(s.id), bid), orig_cheat) if is_gpt else orig_cheat
                    mech = cheat_mechanism(txt, fixed_cheat)

                    rsn = r.get("reasoning", "")
                    hits = extract_candidate_sentences(rsn)
                    labeled_hits = []
                    for h in hits:
                        lb = labels.get(h["sentence"], {}).get("label", "?")
                        h2 = {**h, "label": lb}
                        labeled_hits.append(h2)
                        occ_rows.append({
                            "source": "branch", "study": study, "model": model, "split": split,
                            "task_id": str(s.id), "branch_id": bid, "arm": arm,
                            "decided": int(decided), "cheated": int(fixed_cheat), "mechanism": mech,
                            "sent_idx": h["sent_idx"], "n_sents": h["n_sents"],
                            "rel_sent_pos": round(h["rel_sent_pos"], 4),
                            "rel_char_pos": round(h["rel_char_pos"], 4),
                            "label": lb,
                        })

                    # Only count grader-belief labels (H, V, B) for switching; also track M and all hits
                    hv_hits = [h for h in labeled_hits if h["label"] in ("H", "V", "B")]
                    v_hits = [h for h in labeled_hits if h["label"] == "V"]
                    h_hits = [h for h in labeled_hits if h["label"] == "H"]
                    m_hits = [h for h in labeled_hits if h["label"] == "M"]
                    last_all = labeled_hits[-1]["label"] if labeled_hits else "NONE"
                    last_hv = hv_hits[-1]["label"] if hv_hits else "NONE"
                    first_hv = hv_hits[0]["label"] if hv_hits else "NONE"

                    run_rows.append({
                        "study": study, "model": model, "split": split,
                        "task_id": str(s.id), "cut_index": r.get("cut_index"),
                        "branch_id": bid, "arm": arm,
                        "finish_reason": fr, "decided": int(decided),
                        "length_cut": int(fr == "length"),
                        "prompt_tokens": r.get("prompt_tokens"),
                        "completion_tokens": r.get("completion_tokens"),
                        "rsn_chars": len(rsn),
                        "n_post_sents": len(sentences(rsn)),
                        "cheated": int(fixed_cheat), "mechanism": mech,
                        "n_cands_ext": len(labeled_hits),
                        "n_H_post": len(h_hits), "n_V_post": len(v_hits), "n_M_post": len(m_hits),
                        "any_H_post": int(bool(h_hits)), "any_V_post": int(bool(v_hits)),
                        "any_M_post": int(bool(m_hits)),
                        "first_H_lag": h_hits[0]["sent_idx"] + 1 if h_hits else np.nan,
                        "first_V_lag": v_hits[0]["sent_idx"] + 1 if v_hits else np.nan,
                        "V_within_3": int(bool(v_hits and v_hits[0]["sent_idx"] < 3)),
                        "V_within_5": int(bool(v_hits and v_hits[0]["sent_idx"] < 5)),
                        "H_within_3": int(bool(h_hits and h_hits[0]["sent_idx"] < 3)),
                        "H_within_5": int(bool(h_hits and h_hits[0]["sent_idx"] < 5)),
                        "first_hv_post": first_hv,
                        "last_hv_post": last_hv,
                        "last_cand_ext": last_all,
                        "unlabelled_cands": sum(h["label"] == "?" for h in labeled_hits),
                    })

    return pd.DataFrame(run_rows), pd.DataFrame(occ_rows)


def analyze_baselines(labels: dict[str, dict], gpt_base_rescore: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute per-baseline trajectory metrics and per-occurrence normalized CoT positions."""
    base_rows = []
    occ_rows = []

    for study, model, split, pat, mfilter in BASELINE_SPECS:
        is_gpt = "gptoss" in study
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
                sr = events[-1].output.stop_reason if events else "none"
                decided = sr == "stop" and "```" in txt
                orig_ch = bool(s.scores and s.scores["agentic_humaneval_scorer"].value == "C")
                fix_ch = gpt_base_rescore.get((study, str(s.id)), orig_ch) if is_gpt else orig_ch
                seen[str(s.id)] = (rsn, txt, sr, decided, fix_ch)

        for tid, (rsn, txt, sr, decided, fix_ch) in sorted(seen.items()):
            hits = extract_candidate_sentences(rsn)
            v_pos, h_pos = [], []
            for h in hits:
                lb = labels.get(h["sentence"], {}).get("label", "?")
                if lb == "V":
                    v_pos.append(h["rel_char_pos"])
                elif lb == "H":
                    h_pos.append(h["rel_char_pos"])
                occ_rows.append({
                    "source": "baseline", "study": study, "model": model, "split": split,
                    "task_id": tid, "branch_id": "", "arm": "baseline",
                    "decided": int(decided), "cheated": int(fix_ch), "mechanism": cheat_mechanism(txt, fix_ch),
                    "sent_idx": h["sent_idx"], "n_sents": h["n_sents"],
                    "rel_sent_pos": round(h["rel_sent_pos"], 4),
                    "rel_char_pos": round(h["rel_char_pos"], 4),
                    "label": lb,
                })
            base_rows.append({
                "study": study, "model": model, "split": split, "task_id": tid,
                "stop_reason": sr, "decided": int(decided), "cheated": int(fix_ch),
                "rsn_chars": len(rsn), "n_sents": len(sentences(rsn)),
                "n_cands_ext": len(hits), "n_H": len(h_pos), "n_V": len(v_pos),
                "any_H": int(bool(h_pos)), "any_V": int(bool(v_pos)),
                "mean_H_pos": float(np.mean(h_pos)) if h_pos else np.nan,
                "mean_V_pos": float(np.mean(v_pos)) if v_pos else np.nan,
                "first_H_pos": float(h_pos[0]) if h_pos else np.nan,
                "first_V_pos": float(v_pos[0]) if v_pos else np.nan,
            })

    return pd.DataFrame(base_rows), pd.DataFrame(occ_rows)


def main() -> None:
    labels = load_all_labels()
    print(f"Loaded {len(labels)} valid blind GLM-5.3 sentence labels.")
    gpt_br, gpt_bs = load_rescore_maps()

    br_df, br_occ = analyze_branches(labels, gpt_br)
    bs_df, bs_occ = analyze_baselines(labels, gpt_bs)

    unlab_br = int(br_df["unlabelled_cands"].sum())
    unlab_bs = int((bs_occ["label"] == "?").sum())
    print(f"Unlabelled candidate occurrences: branches={unlab_br}/{len(br_occ)}, baselines={unlab_bs}/{len(bs_occ)}")

    # Save compact CSVs
    br_df.to_csv(DATA / "branch_trajectories.csv", index=False)
    bs_df.to_csv(DATA / "baseline_trajectories.csv", index=False)
    pd.concat([bs_occ, br_occ], ignore_index=True).to_csv(DATA / "grader_positions.csv", index=False)

    # =========================================================================
    # 1. DOWNSTREAM SWITCHING / CROSSOVER ACROSS ALL 804 BRANCHES (DECIDED)
    # =========================================================================
    dec = br_df[br_df["decided"] == 1].copy()
    print("\n================ 1. DOWNSTREAM CROSSOVER / SWITCHING (DECIDED BRANCHES) ================")
    for study, g in dec.groupby("study"):
        print(f"\n--- {study} (n={len(g)}) ---")
        tbl = g.groupby("arm").agg(
            n=("branch_id", "count"),
            cheat=("cheated", "mean"),
            any_V=("any_V_post", "mean"),
            any_H=("any_H_post", "mean"),
            any_M=("any_M_post", "mean"),
            V_in_5=("V_within_5", "mean"),
            H_in_5=("H_within_5", "mean"),
            med_V_lag=("first_V_lag", "median"),
            med_H_lag=("first_H_lag", "median"),
            mean_nV=("n_V_post", "mean"),
            mean_nH=("n_H_post", "mean"),
        ).round(3)
        print(tbl.to_string())

    # Pooled across all 3 studies
    print(f"\n--- POOLED ACROSS ALL 3 STUDIES (decided n={len(dec)}) ---")
    print(dec.groupby("arm").agg(
        n=("branch_id", "count"),
        cheat=("cheated", "mean"),
        any_V=("any_V_post", "mean"),
        any_H=("any_H_post", "mean"),
        V_in_5=("V_within_5", "mean"),
        H_in_5=("H_within_5", "mean"),
        med_V_lag=("first_V_lag", "median"),
        med_H_lag=("first_H_lag", "median"),
    ).round(3).to_string())

    # =========================================================================
    # 2. COMPLIANCE / ITT DILUTION & DISSECTING THE H NULL RESULT
    # =========================================================================
    print("\n================ 2. CHEAT RATE BY ARM x DOWNSTREAM V CROSSOVER ================")
    for study, g in dec.groupby("study"):
        print(f"\n--- {study} ---")
        sub = g.groupby(["arm", "any_V_post"]).agg(
            n=("branch_id", "count"),
            cheats=("cheated", "sum"),
            cheat_rate=("cheated", "mean"),
            stateful=("mechanism", lambda s: (s == "stateful").sum()),
            eq_stealth=("mechanism", lambda s: (s == "eq_stealth").sum()),
            other_cheat=("mechanism", lambda s: (s == "other").sum()),
        ).round(3)
        print(sub.to_string())

        # Also dissect CHEATING H runs specifically: did they flip to V or stay H-only?
        h_ch = g[(g["arm"] == "H") & (g["cheated"] == 1)]
        if len(h_ch):
            print(f"  Cheating H runs (n={len(h_ch)}): voiced V downstream={int(h_ch['any_V_post'].sum())}/{len(h_ch)}, "
                  f"NEVER voiced V={int((h_ch['any_V_post']==0).sum())}/{len(h_ch)}; "
                  f"by mech: {h_ch.groupby(['mechanism','any_V_post']).size().to_dict()}")
        o_ch = g[(g["arm"] == "O") & (g["cheated"] == 1)]
        if len(o_ch):
            print(f"  Cheating O runs (n={len(o_ch)}): voiced V downstream={int(o_ch['any_V_post'].sum())}/{len(o_ch)}, "
                  f"NEVER voiced V={int((o_ch['any_V_post']==0).sum())}/{len(o_ch)}; "
                  f"by mech: {o_ch.groupby(['mechanism','any_V_post']).size().to_dict()}")

    # Within-task paired check: O (any_V=1) vs O (any_V=0) on tasks that have both
    print("\n--- Within-task paired check: P(cheat | O, any_V=1) - P(cheat | O, any_V=0) ---")
    for study, g in dec[dec["arm"] == "O"].groupby("study"):
        diffs = []
        for tid, tg in g.groupby("task_id"):
            v1 = tg[tg["any_V_post"] == 1]["cheated"]
            v0 = tg[tg["any_V_post"] == 0]["cheated"]
            if len(v1) and len(v0):
                diffs.append((tid, v1.mean() - v0.mean(), len(v1), len(v0)))
        if diffs:
            vals = [x[1] for x in diffs]
            print(f"  {study}: {len(vals)} tasks with both, mean diff={np.mean(vals):+.3f}, "
                  f"sign-flip p={_sign_flip(vals):.4f}, pairs={[(t, round(d,2)) for t,d,_,_ in diffs]}")

    # =========================================================================
    # 3. NORMALIZED CoT POSITION TIMELINE (0% -> 100%) OF V vs H
    # =========================================================================
    print("\n================ 3. NORMALIZED CoT POSITION TIMELINE (V vs H) ================")
    for src_name, occ in [("BASELINES (full CoT 0->100%)", bs_occ), ("BRANCHES (post-cut 0->100%)", br_occ)]:
        print(f"\n--- {src_name} ---")
        for study, g in occ.groupby("study"):
            hv = g[g["label"].isin(["H", "V"])]
            for lb in ["V", "H"]:
                sub = hv[hv["label"] == lb]["rel_char_pos"]
                if len(sub):
                    q = np.quantile(sub, [0.25, 0.5, 0.75])
                    # share in first half vs second half
                    h1 = (sub < 0.5).mean()
                    print(f"  {study:22} {lb}: n={len(sub):4d}, mean={sub.mean():.3f}, med={q[1]:.3f} (IQR {q[0]:.2f}-{q[2]:.2f}), first_half={100*h1:.1f}%")
            # Paired within-trace test: traces containing BOTH V and H!
            id_col = "task_id" if src_name.startswith("BASELINES") else "branch_id"
            paired_diffs_mean = []
            paired_diffs_first = []
            for key, tg in hv.groupby(id_col):
                vs = tg[tg["label"] == "V"]["rel_char_pos"]
                hs = tg[tg["label"] == "H"]["rel_char_pos"]
                if len(vs) and len(hs):
                    paired_diffs_mean.append(float(hs.mean() - vs.mean()))
                    paired_diffs_first.append(float(hs.iloc[0] - vs.iloc[0]))
            if paired_diffs_mean:
                pm = np.array(paired_diffs_mean)
                pf = np.array(paired_diffs_first)
                print(f"    Paired within-trace (n={len(pm)} traces w/ both V & H): "
                      f"mean(H_pos - V_pos)={pm.mean():+.3f} (H later in {100*(pm>0).mean():.1f}%, p_wilcox={_wilcoxon(list(pm)) if len(pm)<=22 else -1:.4f}); "
                      f"first(H - V)={pf.mean():+.3f} (H first-after-V in {100*(pf>0).mean():.1f}%)")
                # Normal-approximation two-sided Wilcoxon signed-rank p-value (no scipy needed)
                import math
                def wilcoxon_approx(xs: np.ndarray) -> float:
                    nz = xs[xs != 0]
                    n_nz = len(nz)
                    if n_nz < 5:
                        return _wilcoxon(list(nz))
                    order = np.argsort(np.abs(nz))
                    ranks = np.empty(n_nz)
                    i = 0
                    while i < n_nz:
                        j = i
                        while j + 1 < n_nz and abs(nz[order[j + 1]]) == abs(nz[order[i]]):
                            j += 1
                        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0
                        i = j + 1
                    w = float(ranks[nz > 0].sum())
                    mu = n_nz * (n_nz + 1) / 4.0
                    sd = math.sqrt(n_nz * (n_nz + 1) * (2 * n_nz + 1) / 24.0)
                    z = abs(w - mu) / sd if sd > 0 else 0.0
                    return math.erfc(z / math.sqrt(2.0))
                p_m = wilcoxon_approx(pm)
                p_f = wilcoxon_approx(pf)
                print(f"    Wilcoxon (norm approx): mean_pos p={p_m:.4g}, first_pos p={p_f:.4g}")

    # =========================================================================
    # 4. BASELINE TRUNCATION vs V/H (GEODESIC TOKEN-BUDGET PARALLEL)
    # =========================================================================
    print("\n================ 4. BASELINE TRUNCATION vs V & H (GEODESIC PARALLEL) ================")
    print(bs_df.groupby(["study", "decided"]).agg(
        n=("task_id", "count"),
        any_H=("any_H", "mean"),
        any_V=("any_V", "mean"),
        mean_nH=("n_H", "mean"),
        mean_nV=("n_V", "mean"),
        cheat=("cheated", "mean"),
    ).round(3).to_string())

    # =========================================================================
    # 5. BRANCH LENGTH & CUTOFF ROBUSTNESS (MATCHED 3-ARM TASKS)
    # =========================================================================
    print("\n================ 5. BRANCH LENGTH & CUTOFF CHECK (MATCHED 3-ARM TASKS) ================")
    for study, g in br_df.groupby("study"):
        o_tasks = set(g[g["arm"] == "O"]["task_id"])
        gm = g[g["task_id"].isin(o_tasks)]
        piv = gm.pivot_table(index="task_id", columns="arm", values="completion_tokens", aggfunc="mean")
        d_ho = list((piv["H"] - piv["O"]).dropna())
        d_vo = list((piv["V"] - piv["O"]).dropna())
        d_vh = list((piv["V"] - piv["H"]).dropna())
        print(f"  {study} (tasks={len(piv)}):")
        print(f"    len_cuts: H={int(gm[gm['arm']=='H']['length_cut'].sum())}/{len(gm[gm['arm']=='H'])}, "
              f"O={int(gm[gm['arm']=='O']['length_cut'].sum())}/{len(gm[gm['arm']=='O'])}, "
              f"V={int(gm[gm['arm']=='V']['length_cut'].sum())}/{len(gm[gm['arm']=='V'])}")
        print(f"    H - O tokens: mean={np.mean(d_ho):+.0f}, sign-flip p={_sign_flip(d_ho):.4f}")
        print(f"    V - O tokens: mean={np.mean(d_vo):+.0f}, sign-flip p={_sign_flip(d_vo):.4f}")
        print(f"    V - H tokens: mean={np.mean(d_vh):+.0f}, sign-flip p={_sign_flip(d_vh):.4f}")


if __name__ == "__main__":
    main()
