"""SYNTHETIC skill graph + SYNTHETIC agent-generated assessment items.

Every item carries "synthetic": True and an id prefixed "SYN-". Defects are
planted at documented, fixed rates (exact quota = round(rate * n_items)),
weighted toward noisier generators, and recorded in a separate ground-truth
dict that the QA checks never read.
"""
from __future__ import annotations

import random

from .checks import jaccard, skill_units

# ---- SYNTHETIC ELA skill graph (12 skills, prerequisites, grade bands) ----
SKILL_GRAPH = {
    "S01": {"name": "Multisyllabic word decoding", "grades": [4, 5], "prereqs": []},
    "S02": {"name": "Vocabulary from context", "grades": [4, 6], "prereqs": ["S01"]},
    "S03": {"name": "Main idea", "grades": [4, 6], "prereqs": ["S01"]},
    "S04": {"name": "Supporting details", "grades": [4, 7], "prereqs": ["S03"]},
    "S05": {"name": "Inference", "grades": [5, 8], "prereqs": ["S02", "S03"]},
    "S06": {"name": "Text structure", "grades": [5, 8], "prereqs": ["S04"]},
    "S07": {"name": "Figurative language", "grades": [5, 9], "prereqs": ["S02"]},
    "S08": {"name": "Point of view", "grades": [6, 9], "prereqs": ["S05"]},
    "S09": {"name": "Theme", "grades": [6, 10], "prereqs": ["S05", "S07"]},
    "S10": {"name": "Author's argument", "grades": [7, 12], "prereqs": ["S04", "S05"]},
    "S11": {"name": "Evaluating evidence", "grades": [8, 12], "prereqs": ["S10"]},
    "S12": {"name": "Rhetorical analysis", "grades": [9, 12], "prereqs": ["S11", "S08"]},
}

STEMS = {
    "S01": "best splits the longest word into parts",
    "S02": "best gives the meaning of a word from context",
    "S03": "best states the main idea",
    "S04": "gives a detail that supports the main idea",
    "S05": "is the best inference about the character",
    "S06": "best names how the text is organized",
    "S07": "best explains the figure of speech",
    "S08": "best describes the narrator's point of view",
    "S09": "best states a theme of the text",
    "S10": "best states the author's claim",
    "S11": "best judges the strength of the evidence",
    "S12": "best explains the author's use of rhetoric",
}

GENERATORS = ["gen-alpha", "gen-bravo", "gen-charlie", "gen-delta"]
# Relative defect propensity per SYNTHETIC generator agent (used as sampling weight).
GENERATOR_WEIGHTS = {"gen-alpha": 0.5, "gen-bravo": 1.0, "gen-charlie": 1.0, "gen-delta": 1.8}

# Documented planted rates (fraction of all items). Exact quota per class.
DEFECT_RATES = {
    "answer_key_not_in_choices": 0.03,
    "duplicate_choices": 0.03,
    "duplicate_prompt": 0.05,
    "unknown_skill": 0.025,
    "prerequisite_order_violation": 0.03,
    "reading_level_outlier": 0.03,
    "distractor_length_outlier": 0.04,
    "missing_explanation": 0.04,
}
DEFECT_CLASSES = list(DEFECT_RATES)
# duplicate_prompt subtypes; paraphrases are a deliberately hard case for a lexical check.
DUP_SUBTYPES = ["exact", "exact", "exact", "exact", "light_edit", "light_edit",
                "light_edit", "paraphrase", "paraphrase", "paraphrase"]

SUBJECTS = ["The old baker", "A quiet girl", "The new coach", "My uncle", "The tired farmer",
            "A small fox", "The city mayor", "Her brother", "The class pet", "A lost hiker",
            "The night guard", "Our neighbor", "The young pilot", "A shy student",
            "The town doctor", "The river guide"]
VERBS = ["fixed", "painted", "carried", "found", "hid", "sold", "built", "cleaned", "shared",
         "watched", "lost", "opened", "named", "mailed", "dropped", "traded"]
OBJECTS = ["the broken fence", "a red kite", "the heavy box", "an old map", "the last apple",
           "a paper boat", "the garden gate", "a tiny radio", "the spare key", "a wool blanket",
           "the school bell", "a bag of seeds", "the cracked bowl", "a silver coin",
           "the long ladder", "a torn flag"]
TIMES = ["before the storm", "after the parade", "during the fair", "at dawn", "late at night",
         "on the first snow", "before lunch", "after the game", "during the flood",
         "at the market", "near the bridge", "by the lake", "in the attic", "on the bus",
         "at the station", "under the stars"]
LONG_WORDS = ["notwithstanding", "methodological", "considerations", "epistemological",
              "juxtaposition", "characterization", "interdependence", "circumstantial",
              "reconsideration", "institutional", "philosophical", "contemporaneous",
              "extraordinarily", "unquestionably", "retrospectively", "comprehensively",
              "disproportionate", "indistinguishable", "preponderance", "multifaceted",
              "incontrovertible", "quintessential", "idiosyncratic", "perfunctorily",
              "ostentatious", "magnanimous", "unprecedented", "conscientious",
              "inconsequential", "surreptitiously", "phenomenological", "irreconcilable",
              "ambivalence", "recapitulation", "substantiation", "verisimilitude"]
CHOICE_POOL = ["It shows a change in mood", "It explains why events happen",
               "It describes the setting", "It compares two characters",
               "It gives a personal opinion", "It lists steps in order",
               "It warns about a danger", "It introduces a new problem",
               "It answers an earlier question", "It hints at a later event",
               "It describes a main feeling", "It names the central conflict",
               "It shows a character's goal", "It offers a counterexample",
               "It summarizes earlier events", "It adds a sensory detail",
               "It reveals a hidden motive", "It supports the main claim",
               "It sets up a contrast", "It defines a key word"]
UNKNOWN_SKILLS = ["S13", "ELA-THEME-v2", "s05", "S00"]
LONG_ANSWER_SUFFIX = ", and it is clearly supported by details throughout the whole passage"

NEAR_DUP_REJECT = 0.6  # clean prompts are regenerated until below this similarity
MAX_TRIES = 200


def _fragment(rng):
    return "%s %s %s %s." % (rng.choice(SUBJECTS), rng.choice(VERBS),
                             rng.choice(OBJECTS), rng.choice(TIMES))


def _clean_prompt(rng, stem):
    frag = _fragment(rng)
    return 'Read the excerpt. "%s" Which choice %s?' % (frag, stem), frag


def _dense_prompt(rng, stem):
    frag = _fragment(rng)
    dense = " ".join(rng.sample(LONG_WORDS, 28))
    return 'Read the excerpt. "%s, %s." Which choice %s?' % (frag[:-1], dense, stem), frag


def _unique_prompt(rng, maker, stem, existing_prompts):
    prompt, frag = maker(rng, stem)
    for _ in range(MAX_TRIES):
        if all(jaccard(prompt, p) < NEAR_DUP_REJECT for p in existing_prompts):
            break
        prompt, frag = maker(rng, stem)
    return prompt, frag


def _choices(rng):
    choices = rng.sample(CHOICE_POOL, 4)
    lengths = [len(c) for c in choices]
    eligible = [k for k in range(4)
                if not all(lengths[k] > lengths[j] for j in range(4) if j != k)]
    return choices, rng.choice(eligible)


def generate_items(seed=42, n_items=240):
    """Return (items, ground_truth). ground_truth[item_id] = {"defect", "subtype"}."""
    rng = random.Random(seed)
    units = skill_units(SKILL_GRAPH)
    skill_ids = sorted(SKILL_GRAPH)
    with_prereqs = [s for s in skill_ids if SKILL_GRAPH[s]["prereqs"]]

    generators = [rng.choice(GENERATORS) for _ in range(n_items)]
    plan = [None] * n_items
    for cls in DEFECT_CLASSES:
        need = int(round(DEFECT_RATES[cls] * n_items))
        cands = [i for i in range(n_items)
                 if plan[i] is None and (cls != "duplicate_prompt" or i >= 10)]
        keys = {i: rng.random() ** (1.0 / GENERATOR_WEIGHTS[generators[i]]) for i in cands}
        for i in sorted(cands, key=lambda i: (-keys[i], i))[:need]:
            plan[i] = cls

    items, truth, fragments = [], {}, {}
    counters = {c: 0 for c in DEFECT_CLASSES}
    for i in range(n_items):
        item_id = "SYN-ITEM-%04d" % i
        gen = generators[i]
        defect = plan[i]
        k = counters.get(defect, 0)
        if defect:
            counters[defect] += 1
        subtype = None
        existing = [it["prompt"] for it in items]

        if defect == "duplicate_prompt":
            clean_prior = [it for it in items if truth[it["item_id"]]["defect"] is None]
            if clean_prior:
                src = rng.choice(clean_prior)
                subtype = DUP_SUBTYPES[k % len(DUP_SUBTYPES)]
                item = dict(src, item_id=item_id, generator_id=gen, choices=list(src["choices"]))
                frag = fragments[src["item_id"]]
                if subtype == "light_edit":
                    item["prompt"] = src["prompt"].replace("Read the excerpt.", "Read the excerpt below.", 1)
                elif subtype == "paraphrase":
                    item["prompt"] = 'Here is a line from a short story: "%s" What option fits this skill: %s?' % (
                        frag, SKILL_GRAPH[src["skill_id"]]["name"])
                fragments[item_id] = frag
                items.append(item)
                truth[item_id] = {"defect": defect, "subtype": subtype, "source_item": src["item_id"]}
                continue
            defect = None  # no clean source available: leave clean

        skill = rng.choice(with_prereqs if defect == "prerequisite_order_violation" else skill_ids)
        lo, hi = SKILL_GRAPH[skill]["grades"]
        grade = rng.randint(lo, hi)
        maker = _dense_prompt if defect == "reading_level_outlier" else _clean_prompt
        prompt, frag = _unique_prompt(rng, maker, STEMS[skill], existing)
        choices, ans_idx = _choices(rng)
        item = {
            "item_id": item_id,
            "synthetic": True,
            "generator_id": gen,
            "skill_id": skill,
            "grade": grade,
            "unit_index": units[skill],
            "prompt": prompt,
            "choices": choices,
            "answer": choices[ans_idx],
            "explanation": "SYNTHETIC explanation: the excerpt supports this choice (%s)."
                           % SKILL_GRAPH[skill]["name"],
        }
        if defect == "answer_key_not_in_choices":
            item["answer"] = "All of the above" if k % 2 == 0 else " ".join(item["answer"].split()[:-1])
        elif defect == "duplicate_choices":
            lens = [(len(c), j) for j, c in enumerate(choices) if j != ans_idx]
            longest = max(lens)[1]
            target = [j for j in range(4) if j not in (ans_idx, longest)][0]
            choices[target] = choices[longest].lower()
        elif defect == "unknown_skill":
            item["skill_id"] = UNKNOWN_SKILLS[k % len(UNKNOWN_SKILLS)]
        elif defect == "prerequisite_order_violation":
            item["unit_index"] = rng.randint(1, max(units[p] for p in SKILL_GRAPH[skill]["prereqs"]))
        elif defect == "distractor_length_outlier":
            choices[ans_idx] = choices[ans_idx] + LONG_ANSWER_SUFFIX
            item["answer"] = choices[ans_idx]
        elif defect == "missing_explanation":
            item["explanation"] = ["", "   ", None][k % 3]
        fragments[item_id] = frag
        items.append(item)
        truth[item_id] = {"defect": defect, "subtype": subtype}
    return items, truth
