# bloomy-curriculum-qa-gate (prototype, SYNTHETIC data only)

An inspectable QA-gate prototype for agent-generated ELA assessment items, plus a mastery-gate
false-pass / false-hold analysis. It runs offline and deterministically and uses only the Python 3.8+ standard library.
It does not use the network or API keys, and it has no real student or curriculum data.

Bloomy has publicly described its own internal specs, verification harnesses and QA gates. This repo is an
outside, self-contained illustration of one way such a gate and its calibration report could look. It does
not claim anything is missing from Bloomy's process.

## Run
```
python -m unittest discover -s tests -v     # test suite
python demo.py                               # writes reports/qa_report.json + reports/qa_report.md, prints headline
python demo.py --seed 7 --out reports_seed7  # another deterministic run
```

**Execution status:** this code was written in an environment **without code execution**. The tests and demo
have **not been run** yet. `reports/qa_report.*` are placeholders until you run `python demo.py`.

## What is SYNTHETIC
- `bloomy_qa/synthetic.py`: a 12-skill ELA graph (prerequisites, grade bands 4-12) and 240 items from 4 fake
  "generator agents" (`gen-alpha` .. `gen-delta`). Every item has `"synthetic": true` and an id `SYN-ITEM-####`.
- Planted defects use exact quotas: round(rate x 240) items per class. They are weighted toward noisier generators
  (weights alpha 0.5, bravo 1.0, charlie 1.0, delta 1.8). Each item gets at most one defect:

| class | severity | rate | count |
|---|---|---|---|
| answer_key_not_in_choices | block | 3% | 7 |
| duplicate_choices | block | 3% | 7 |
| duplicate_prompt (exact / light edit / paraphrase) | block | 5% | 12 |
| unknown_skill | block | 2.5% | 6 |
| prerequisite_order_violation (unit not after prereqs) | block | 3% | 7 |
| reading_level_outlier (fog-style proxy > grade+12) | warn | 3% | 7 |
| distractor_length_outlier (correct strictly longest and >= 1.5x mean) | warn | 4% | 10 |
| missing_explanation | warn | 4% | 10 |

- `bloomy_qa/mastery.py` uses 600 SYNTHETIC students. Each has a latent P(correct): half are drawn from U(.85,.98)
  and half from U(.40,.84). True mastery means P >= 0.85. Each student makes 30 Bernoulli attempts.

## Gate and evaluation
- Each check returns block or warn. An item is blocked if any finding has block severity.
- The report shows defect-class counts, flag and block rates per generator, and per-class TP/FP/FN with precision
  and recall against the planted labels. It also gives item-level and block-level precision/recall and lists
  every missed planted item.
- Expected, unverified miss: paraphrased duplicates reuse the excerpt but reword the question. A lexical Jaccard
  check at >= 0.8 should miss them, so I expect duplicate_prompt recall to be below 100%. The report shows the actual number.
- Mastery: the policy uses a rolling 10-attempt window, starting at attempt 10. It sweeps 70/80/90/95%. With a
  window of 10, 95% effectively means 10/10. The recommended threshold minimizes 2 x false-pass rate + 1 x
  false-hold rate (ties go to the higher threshold). The data decides the recommendation, and 90% is not preferred.
  The report also lists the lowest threshold with a false-pass rate of 5% or less.
- Determinism: the JSON is canonical (sorted keys, no timestamps) and hashed with SHA-256 into `report_hash`.
  The same seed should give the same hash, and a test checks this.

## Limitations
- I built the clean items so they don't trigger the checks. Precision on this data is therefore optimistic.
  Real items will produce false positives that need tuning.
- The readability proxy is crude: words per sentence plus the share of 8+ letter words. It only flags text that is
  too hard, not text that is too easy. It doesn't replace a validated Lexile or other readability measure.
- The near-duplicate check is lexical. Catching semantic duplicates needs embeddings or an LLM judge, which is
  out of scope offline.
- Simulated students don't learn during attempts, and the data includes no item difficulty or guessing model.
  Real calibration needs real response logs under appropriate privacy review.
- The cost weights (2:1) are an assumption and should be set with teachers.

## Wiring in real item exports
Export items as a JSON list of `{item_id, generator_id, skill_id, grade, unit_index, prompt, choices[], answer,
explanation}`. Export the skill graph as `{skill_id: {name, grades:[lo,hi], prereqs:[...]}}`. Then run
`python demo.py --items items.json --skills skills.json` for a gate-only summary. That mode has no ground truth,
so it reports no precision or recall. To use it as a CI gate on each agent fleet batch, fail the batch when
`n_block > 0`, and track `per_generator` rates over time. To measure precision and recall, have humans label a
sample of real items and pass those labels to `score_against_truth`.

## Files
`bloomy_qa/{checks,synthetic,gate,mastery,report}.py`, `demo.py`, `tests/test_qa_gate.py`, `reports/`.
