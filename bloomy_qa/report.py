"""Build deterministic JSON + Markdown reports (no timestamps, sorted keys, SHA-256 hash)."""
from __future__ import annotations

import hashlib
import json
import os

from . import SYNTHETIC_BANNER
from .checks import SEVERITY
from .gate import run_gate, score_against_truth, summarize
from .mastery import THRESHOLDS, MASTERY_CUTOFF, recommend, simulate_students, sweep
from .synthetic import DEFECT_RATES, GENERATOR_WEIGHTS, SKILL_GRAPH, generate_items


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def build_report(seed=42, n_items=240, n_students=600, window=10, min_attempts=10, max_attempts=30):
    items, truth = generate_items(seed, n_items)
    results = run_gate(items, SKILL_GRAPH)
    summary = summarize(results)
    scoring = score_against_truth(results, truth)
    students = simulate_students(seed, n_students, max_attempts)
    rows = sweep(students, THRESHOLDS, window, min_attempts)
    rec = recommend(rows)
    row90 = next(r for r in rows if r["threshold_pct"] == 90)
    report = {
        "synthetic": True,
        "banner": SYNTHETIC_BANNER,
        "seed": seed,
        "dataset": {"n_skills": len(SKILL_GRAPH), "n_items": len(items),
                    "planted_rates": DEFECT_RATES, "generator_weights": GENERATOR_WEIGHTS,
                    "planted_counts": scoring["planted_counts"],
                    "n_planted_items": sum(scoring["planted_counts"].values())},
        "gate": dict(summary, severity=SEVERITY),
        "gate_vs_ground_truth": {k: v for k, v in scoring.items() if k != "planted_counts"},
        "mastery": {"n_students": n_students, "mastery_cutoff_p_correct": MASTERY_CUTOFF,
                    "window": window, "min_attempts": min_attempts, "max_attempts": max_attempts,
                    "sweep": rows, "recommendation": rec},
        "flagged_items": [r for r in results if r["findings"]],
    }
    report["headline"] = {
        "items": len(items),
        "blocked": summary["n_block"],
        "block_rate": summary["block_rate"],
        "warn_only": summary["n_with_warnings_only"],
        "planted_defect_items": report["dataset"]["n_planted_items"],
        "item_level_precision": scoring["item_level_any_finding"]["precision"],
        "item_level_recall": scoring["item_level_any_finding"]["recall"],
        "block_precision": scoring["block_level"]["precision"],
        "block_recall": scoring["block_level"]["recall"],
        "classes_with_misses": scoring["classes_with_misses"],
        "mastery90_false_pass_rate": row90["false_pass_rate"],
        "mastery90_false_hold_rate": row90["false_hold_rate"],
        "recommended_threshold_pct": rec["recommended_threshold_pct"],
    }
    report["report_hash"] = hashlib.sha256(canonical(report).encode("ascii")).hexdigest()
    return report


def _fmt(x):
    return "n/a" if x is None else ("%.1f%%" % (100 * x) if isinstance(x, float) else str(x))


def render_markdown(rep):
    h, L = rep["headline"], []
    L += ["# Bloomy curriculum QA gate - report (SYNTHETIC)", "", "> **%s**" % rep["banner"], "",
          "Seed: `%s` | report hash: `%s`" % (rep["seed"], rep["report_hash"]), "", "## Headline", ""]
    for k, v in h.items():
        L.append("- **%s**: %s" % (k, v if isinstance(v, dict) else _fmt(v)))
    L += ["", "## Gate: detected findings by check", "", "| check | severity | planted | detected | TP | FP | FN | precision | recall |",
          "|---|---|---|---|---|---|---|---|---|"]
    pc = rep["gate_vs_ground_truth"]["per_class"]
    for c, sev in rep["gate"]["severity"].items():
        p = pc[c]
        L.append("| %s | %s | %d | %d | %d | %d | %d | %s | %s |" % (
            c, sev, rep["dataset"]["planted_counts"][c], rep["gate"]["detected_counts"][c],
            p["tp"], p["fp"], p["fn"], _fmt(p["precision"]), _fmt(p["recall"])))
    L += ["", "## Per-generator rates (SYNTHETIC generator agents)", "",
          "| generator | items | flagged | blocked | flag rate | block rate |", "|---|---|---|---|---|---|"]
    for g, v in rep["gate"]["per_generator"].items():
        L.append("| %s | %d | %d | %d | %s | %s |" % (g, v["items"], v["flagged"], v["blocked"],
                                                     _fmt(v["flag_rate"]), _fmt(v["block_rate"])))
    L += ["", "## Missed planted defects (reported honestly)", ""]
    missed = rep["gate_vs_ground_truth"]["missed_items"]
    L += ["- %s: %s (%s)" % (m["item_id"], m["defect"], m["subtype"] or "-") for m in missed] or ["- none"]
    m = rep["mastery"]
    L += ["", "## Mastery-gate threshold sweep (SYNTHETIC students)", "",
          "%d students, true mastery = latent P(correct) >= %.2f; rolling window %d, min attempts %d, max %d." % (
              m["n_students"], m["mastery_cutoff_p_correct"], m["window"], m["min_attempts"], m["max_attempts"]), "",
          "| threshold | needs k/window | false pass | false hold | mean attempts to advance |", "|---|---|---|---|---|"]
    for r in m["sweep"]:
        L.append("| %d%% | %d/%d | %s (%d/%d) | %s (%d/%d) | %s |" % (
            r["threshold_pct"], r["min_correct_in_window"], m["window"], _fmt(r["false_pass_rate"]), r["false_pass"],
            r["n_not_mastered"], _fmt(r["false_hold_rate"]), r["false_hold"], r["n_true_mastery"],
            r["mean_attempts_to_advance"]))
    rec = m["recommendation"]
    L += ["", "Recommendation (from data, cost = %s): **%d%%**. Costs: %s" % (
        rec["cost_formula"], rec["recommended_threshold_pct"], rec["costs"]), "",
          "Note: repeated rolling-window checks inflate false passes relative to a single fixed check; "
          "the weights are an assumption to be set with teachers.", ""]
    return "\n".join(L)


def write_reports(rep, out_dir="reports"):
    os.makedirs(out_dir, exist_ok=True)
    jp, mp = os.path.join(out_dir, "qa_report.json"), os.path.join(out_dir, "qa_report.md")
    with open(jp, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rep, sort_keys=True, indent=2) + "\n")
    with open(mp, "w", encoding="utf-8", newline="\n") as f:
        f.write(render_markdown(rep))
    return jp, mp
