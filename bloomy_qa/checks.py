"""Per-item and corpus-level QA checks. Checks never read ground-truth labels."""
from __future__ import annotations

import re

BLOCK, WARN = "block", "warn"
SEVERITY = {
    "answer_key_not_in_choices": BLOCK,
    "duplicate_choices": BLOCK,
    "duplicate_prompt": BLOCK,
    "unknown_skill": BLOCK,
    "prerequisite_order_violation": BLOCK,
    "reading_level_outlier": WARN,
    "distractor_length_outlier": WARN,
    "missing_explanation": WARN,
}
NEAR_DUP_THRESHOLD = 0.8
READING_LEVEL_SLACK = 12.0       # allowed proxy = grade + slack
DISTRACTOR_RATIO = 1.5           # correct answer >= 1.5x mean distractor length

_TOKEN = re.compile(r"[a-z0-9']+")
_SENT = re.compile(r"[.!?]+")


def tokens(text):
    return _TOKEN.findall(str(text or "").lower())


def norm(text):
    return " ".join(str(text or "").lower().split()).strip(" .!?;:,")


def jaccard(a, b):
    sa, sb = set(tokens(a)), set(tokens(b))
    if not sa and not sb:
        return 1.0
    return len(sa & sb) / len(sa | sb)


def skill_units(graph):
    """Topological position (1-based) of each skill; ties broken by id. Raises on cycles/unknown prereqs."""
    for sid, s in graph.items():
        for p in s["prereqs"]:
            if p not in graph:
                raise ValueError("skill %s has unknown prerequisite %s" % (sid, p))
    done, order = set(), []
    while len(order) < len(graph):
        ready = sorted(s for s in graph if s not in done and all(p in done for p in graph[s]["prereqs"]))
        if not ready:
            raise ValueError("cycle in skill graph")
        order.append(ready[0])
        done.add(ready[0])
    return {s: i + 1 for i, s in enumerate(order)}


def reading_level_proxy(text):
    """Fog-style proxy: 0.4 * (avg words per sentence + % words with >= 8 letters)."""
    words = tokens(text)
    if not words:
        return 0.0
    sentences = [s for s in _SENT.split(str(text)) if tokens(s)]
    wps = len(words) / max(1, len(sentences))
    long_share = sum(1 for w in words if len(w.replace("'", "")) >= 8) / len(words)
    return 0.4 * (wps + 100.0 * long_share)


def _finding(check, message):
    return {"check": check, "severity": SEVERITY[check], "message": message}


def check_answer_key(item, ctx):
    if norm(item.get("answer")) not in {norm(c) for c in item.get("choices", [])}:
        return _finding("answer_key_not_in_choices", "answer key %r not among choices" % item.get("answer"))


def check_duplicate_choices(item, ctx):
    ns = [norm(c) for c in item.get("choices", [])]
    if len(set(ns)) < len(ns):
        return _finding("duplicate_choices", "choices repeat after normalization")


def check_unknown_skill(item, ctx):
    if item.get("skill_id") not in ctx["graph"]:
        return _finding("unknown_skill", "skill %r not in skill graph" % item.get("skill_id"))


def check_prereq_order(item, ctx):
    skill = item.get("skill_id")
    if skill not in ctx["graph"]:
        return None
    unit = item.get("unit_index")
    bad = [p for p in ctx["graph"][skill]["prereqs"] if ctx["units"][p] >= unit]
    if bad:
        return _finding("prerequisite_order_violation",
                        "unit %s is not after prerequisite(s) %s" % (unit, ",".join(bad)))


def check_reading_level(item, ctx):
    proxy = reading_level_proxy(item.get("prompt", ""))
    limit = float(item.get("grade", 12)) + READING_LEVEL_SLACK
    if proxy > limit:
        return _finding("reading_level_outlier", "reading proxy %.1f > limit %.1f" % (proxy, limit))


def check_distractor_length(item, ctx):
    choices = [str(c).strip() for c in item.get("choices", [])]
    target = norm(item.get("answer"))
    idx = next((j for j, c in enumerate(choices) if norm(c) == target), None)
    if idx is None or len(choices) < 2:
        return None
    correct = len(choices[idx])
    others = [len(c) for j, c in enumerate(choices) if j != idx]
    mean = sum(others) / len(others)
    if correct > max(others) and correct >= DISTRACTOR_RATIO * mean:
        return _finding("distractor_length_outlier",
                        "correct answer is longest (%d chars vs mean distractor %.1f)" % (correct, mean))


def check_missing_explanation(item, ctx):
    if not str(item.get("explanation") or "").strip():
        return _finding("missing_explanation", "no explanation for the answer key")


ITEM_CHECKS = [check_answer_key, check_duplicate_choices, check_unknown_skill, check_prereq_order,
               check_reading_level, check_distractor_length, check_missing_explanation]


def find_duplicate_prompts(items, threshold=NEAR_DUP_THRESHOLD):
    """Flag each later item whose prompt is (near-)identical to an earlier one."""
    out = {}
    token_sets = [set(tokens(it.get("prompt", ""))) for it in items]
    for j in range(len(items)):
        for i in range(j):
            a, b = token_sets[i], token_sets[j]
            sim = len(a & b) / len(a | b) if (a | b) else 1.0
            if sim >= threshold:
                out[items[j]["item_id"]] = _finding(
                    "duplicate_prompt", "prompt similarity %.2f with %s" % (sim, items[i]["item_id"]))
                break
    return out
