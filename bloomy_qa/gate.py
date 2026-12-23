"""QA gate: run checks, produce verdicts, score against SYNTHETIC ground truth."""
from __future__ import annotations

from .checks import ITEM_CHECKS, SEVERITY, BLOCK, find_duplicate_prompts, skill_units


def _r(x):
    return None if x is None else round(x, 4)


def _ratio(a, b):
    return _r(a / b) if b else None


def run_gate(items, graph):
    ctx = {"graph": graph, "units": skill_units(graph)}
    dups = find_duplicate_prompts(items)
    results = []
    for item in items:
        findings = [f for f in (chk(item, ctx) for chk in ITEM_CHECKS) if f]
        if item["item_id"] in dups:
            findings.append(dups[item["item_id"]])
        verdict = "block" if any(f["severity"] == BLOCK for f in findings) else "pass"
        results.append({"item_id": item["item_id"], "generator_id": item.get("generator_id"),
                        "verdict": verdict, "findings": findings})
    return results


def summarize(results):
    detected = {c: 0 for c in SEVERITY}
    per_gen = {}
    for r in results:
        for f in r["findings"]:
            detected[f["check"]] += 1
        g = per_gen.setdefault(r["generator_id"], {"items": 0, "flagged": 0, "blocked": 0})
        g["items"] += 1
        g["flagged"] += 1 if r["findings"] else 0
        g["blocked"] += 1 if r["verdict"] == "block" else 0
    for g in per_gen.values():
        g["flag_rate"] = _ratio(g["flagged"], g["items"])
        g["block_rate"] = _ratio(g["blocked"], g["items"])
    n = len(results)
    blocked = sum(1 for r in results if r["verdict"] == "block")
    return {"n_items": n, "n_pass": n - blocked, "n_block": blocked, "block_rate": _ratio(blocked, n),
            "n_with_warnings_only": sum(1 for r in results if r["verdict"] == "pass" and r["findings"]),
            "detected_counts": detected, "per_generator": dict(sorted(per_gen.items()))}


def _pr(tp, fp, fn):
    return {"tp": tp, "fp": fp, "fn": fn, "precision": _ratio(tp, tp + fp), "recall": _ratio(tp, tp + fn)}


def score_against_truth(results, truth):
    per_class = {}
    for c in SEVERITY:
        tp = fp = fn = 0
        for r in results:
            planted = truth[r["item_id"]]["defect"] == c
            found = any(f["check"] == c for f in r["findings"])
            tp += planted and found
            fp += found and not planted
            fn += planted and not found
        per_class[c] = _pr(tp, fp, fn)
    any_tp = any_fp = any_fn = b_tp = b_fp = b_fn = 0
    missed_items = []
    for r in results:
        d = truth[r["item_id"]]["defect"]
        planted, flagged = d is not None, bool(r["findings"])
        any_tp += planted and flagged
        any_fp += flagged and not planted
        any_fn += planted and not flagged
        pb, blocked = d is not None and SEVERITY[d] == BLOCK, r["verdict"] == "block"
        b_tp += pb and blocked
        b_fp += blocked and not pb
        b_fn += pb and not blocked
        if d is not None and not any(f["check"] == d for f in r["findings"]):
            missed_items.append({"item_id": r["item_id"], "defect": d,
                                 "subtype": truth[r["item_id"]].get("subtype")})
    missed = {c: v["fn"] for c, v in per_class.items() if v["fn"]}
    planted_counts = {c: 0 for c in SEVERITY}
    for t in truth.values():
        if t["defect"]:
            planted_counts[t["defect"]] += 1
    return {"planted_counts": planted_counts, "per_class": per_class,
            "item_level_any_finding": _pr(any_tp, any_fp, any_fn),
            "block_level": _pr(b_tp, b_fp, b_fn),
            "classes_with_misses": missed, "missed_items": missed_items}
