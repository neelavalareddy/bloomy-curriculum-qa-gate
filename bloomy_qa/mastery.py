"""Mastery-gate simulation on SYNTHETIC students with known true-mastery labels.

Policy under test: after each attempt (once >= min_attempts), compute accuracy
over the last `window` attempts; advance the student the first time accuracy
>= threshold. Integer math avoids float edge cases (95% of 10 => 10/10).
"""
from __future__ import annotations

import random

THRESHOLDS = (70, 80, 90, 95)
MASTERY_CUTOFF = 0.85  # latent P(correct) at or above this = true mastery (SYNTHETIC definition)


def simulate_students(seed=42, n_students=600, max_attempts=30):
    rng = random.Random(seed + 1)
    students = []
    for k in range(n_students):
        p = rng.uniform(0.85, 0.98) if rng.random() < 0.5 else rng.uniform(0.40, 0.84)
        students.append({"student_id": "SYN-STU-%04d" % k, "synthetic": True,
                         "p_correct": round(p, 4), "true_mastery": p >= MASTERY_CUTOFF,
                         "attempts": [1 if rng.random() < p else 0 for _ in range(max_attempts)]})
    return students


def gate_decision(attempts, threshold_pct, window=10, min_attempts=10):
    """Return (advanced, attempt_number_at_advance or None)."""
    for t in range(min_attempts, len(attempts) + 1):
        recent = attempts[max(0, t - window):t]
        if sum(recent) * 100 >= threshold_pct * len(recent):
            return True, t
    return False, None


def evaluate_threshold(students, threshold_pct, window=10, min_attempts=10):
    fp = tp = fh = th = 0
    adv_attempts = []
    for s in students:
        adv, t = gate_decision(s["attempts"], threshold_pct, window, min_attempts)
        if adv:
            adv_attempts.append(t)
        if s["true_mastery"]:
            tp += adv
            fh += not adv
        else:
            fp += adv
            th += not adv
    n_m, n_nm = tp + fh, fp + th
    return {
        "threshold_pct": threshold_pct,
        "min_correct_in_window": -(-threshold_pct * window // 100),
        "n_true_mastery": n_m, "n_not_mastered": n_nm,
        "false_pass": fp, "false_hold": fh, "true_pass": tp, "true_hold": th,
        "false_pass_rate": round(fp / n_nm, 4) if n_nm else None,
        "false_hold_rate": round(fh / n_m, 4) if n_m else None,
        "mean_attempts_to_advance": round(sum(adv_attempts) / len(adv_attempts), 2) if adv_attempts else None,
    }


def sweep(students, thresholds=THRESHOLDS, window=10, min_attempts=10):
    return [evaluate_threshold(students, t, window, min_attempts) for t in thresholds]


def recommend(rows, fp_weight=2.0, fh_weight=1.0, fp_budget=0.05):
    """Pick min weighted cost (false pass weighted 2x by default; ties -> higher threshold)."""
    def cost(r):
        return fp_weight * (r["false_pass_rate"] or 0.0) + fh_weight * (r["false_hold_rate"] or 0.0)
    best = min(rows, key=lambda r: (round(cost(r), 6), -r["threshold_pct"]))
    within = [r["threshold_pct"] for r in rows if (r["false_pass_rate"] or 0.0) <= fp_budget]
    return {"recommended_threshold_pct": best["threshold_pct"], "cost": round(cost(best), 4),
            "cost_formula": "%.1f*false_pass_rate + %.1f*false_hold_rate" % (fp_weight, fh_weight),
            "lowest_threshold_with_false_pass_le_%d_pct" % int(fp_budget * 100): min(within) if within else None,
            "costs": {str(r["threshold_pct"]): round(cost(r), 4) for r in rows}}
