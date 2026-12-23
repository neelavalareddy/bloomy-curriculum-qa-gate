# Bloomy curriculum QA gate - report (SYNTHETIC)

> **SYNTHETIC DATA - generated test fixtures only; not real Bloomy curriculum items and not real student data.**

Seed: `42` | report hash: `feb5d177892a3c669a1ae0c67aa2d37783e6749d0a5e1a374cd6680db857a65e`

## Headline

- **items**: 240
- **blocked**: 36
- **block_rate**: 15.0%
- **warn_only**: 27
- **planted_defect_items**: 66
- **item_level_precision**: 100.0%
- **item_level_recall**: 95.5%
- **block_precision**: 100.0%
- **block_recall**: 92.3%
- **classes_with_misses**: {'duplicate_prompt': 3}
- **mastery90_false_pass_rate**: 36.3%
- **mastery90_false_hold_rate**: 0.0%
- **recommended_threshold_pct**: 95

## Gate: detected findings by check

| check | severity | planted | detected | TP | FP | FN | precision | recall |
|---|---|---|---|---|---|---|---|---|
| answer_key_not_in_choices | block | 7 | 7 | 7 | 0 | 0 | 100.0% | 100.0% |
| duplicate_choices | block | 7 | 7 | 7 | 0 | 0 | 100.0% | 100.0% |
| duplicate_prompt | block | 12 | 9 | 9 | 0 | 3 | 100.0% | 75.0% |
| unknown_skill | block | 6 | 6 | 6 | 0 | 0 | 100.0% | 100.0% |
| prerequisite_order_violation | block | 7 | 7 | 7 | 0 | 0 | 100.0% | 100.0% |
| reading_level_outlier | warn | 7 | 7 | 7 | 0 | 0 | 100.0% | 100.0% |
| distractor_length_outlier | warn | 10 | 10 | 10 | 0 | 0 | 100.0% | 100.0% |
| missing_explanation | warn | 10 | 10 | 10 | 0 | 0 | 100.0% | 100.0% |

## Per-generator rates (SYNTHETIC generator agents)

| generator | items | flagged | blocked | flag rate | block rate |
|---|---|---|---|---|---|
| gen-alpha | 70 | 8 | 2 | 11.4% | 2.9% |
| gen-bravo | 68 | 19 | 12 | 27.9% | 17.6% |
| gen-charlie | 47 | 15 | 8 | 31.9% | 17.0% |
| gen-delta | 55 | 21 | 14 | 38.2% | 25.4% |

## Missed planted defects (reported honestly)

- SYN-ITEM-0165: duplicate_prompt (paraphrase)
- SYN-ITEM-0201: duplicate_prompt (paraphrase)
- SYN-ITEM-0203: duplicate_prompt (paraphrase)

## Mastery-gate threshold sweep (SYNTHETIC students)

600 students, true mastery = latent P(correct) >= 0.85; rolling window 10, min attempts 10, max 30.

| threshold | needs k/window | false pass | false hold | mean attempts to advance |
|---|---|---|---|---|
| 70% | 7/10 | 83.0% (254/306) | 0.0% (0/294) | 11.57 |
| 80% | 8/10 | 65.0% (199/306) | 0.0% (0/294) | 12.25 |
| 90% | 9/10 | 36.3% (111/306) | 0.0% (0/294) | 12.63 |
| 95% | 10/10 | 13.4% (41/306) | 10.2% (30/294) | 14.95 |

Recommendation (from data, cost = 2.0*false_pass_rate + 1.0*false_hold_rate): **95%**. Costs: {'70': 1.6602, '80': 1.3006, '90': 0.7254, '95': 0.37}

Note: repeated rolling-window checks inflate false passes relative to a single fixed check; the weights are an assumption to be set with teachers.
