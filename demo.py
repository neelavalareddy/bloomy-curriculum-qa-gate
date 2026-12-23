"""Demo: build SYNTHETIC dataset, run QA gate + mastery sweep, write reports/, print summary.

Usage:
  python demo.py [--seed 42] [--out reports]
  python demo.py --items my_items.json --skills my_skills.json   # gate-only on an export
"""
import argparse
import json

from bloomy_qa.gate import run_gate, summarize
from bloomy_qa.report import build_report, write_reports


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--students", type=int, default=600)
    ap.add_argument("--out", default="reports")
    ap.add_argument("--items", help="JSON list of item dicts (gate-only mode, no ground truth)")
    ap.add_argument("--skills", help="JSON skill graph {id: {name, grades, prereqs}}")
    a = ap.parse_args()

    if a.items:
        with open(a.items, encoding="utf-8") as f:
            items = json.load(f)
        with open(a.skills, encoding="utf-8") as f:
            graph = json.load(f)
        s = summarize(run_gate(items, graph))
        print(json.dumps(s, indent=2, sort_keys=True))
        return

    rep = build_report(seed=a.seed, n_students=a.students)
    jp, mp = write_reports(rep, a.out)
    print("=== SYNTHETIC DATA ONLY ===")
    print(rep["banner"])
    for k, v in rep["headline"].items():
        print("  %-28s %s" % (k, v))
    print("  %-28s %s" % ("report_hash", rep["report_hash"]))
    print("wrote %s and %s" % (jp, mp))


if __name__ == "__main__":
    main()
