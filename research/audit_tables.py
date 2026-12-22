"""Offline sensitivity and replay summaries. Only public labels are read here."""

import argparse
from collections import Counter
from decimal import Decimal
import json
import random
from statistics import quantiles

from .audit_plot import plot
from .audit_replication import plan as replication_plan
from .audit_consistency import contrasts, decisions
from .robust_tables import STUDY as ROBUST, SCENARIOS, DETAILS, group_cases
from .rq3_tables import families, totals, DRAWS, SEED
from .sample100 import positions
from .semantic_tables import DBS, rows
from .tables import ROOT, csv_bytes, percent, sha
from .variability_tables import HIT, DECLINE, STUDY as RUNS, groups

STUDY = ROOT / "experiments/2026-12-22-audit"
MINI = ROOT / "experiments/2026-12-20-mini"
POLICIES = ("r1", "at_least_two", "all_three", "refuse_all")
COSTS = (0, 0.5, 1)
PENALTIES = (0, 1, 2, 5, 10)


def verify_inputs():
    for line in (STUDY / "inputs.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError(f"Changed input: {name}")


def standardized(blocks):
    """Use later-nonmatch counts for both rates on common support."""
    n = sum(b[2] for b in blocks)
    if not n or any(nr <= 0 or nl <= 0 for nr, _, nl, _ in blocks):
        raise ValueError("Both groups must occur in every family")
    repeated = 100 * sum(dr * nl / nr for nr, dr, nl, _ in blocks) / n
    later = 100 * sum(b[3] for b in blocks) / n
    return repeated, later, later - repeated


def draw(strata, rng):
    n = sum(size for size, _ in strata)
    return (
        sum(
            size * standardized(rng.choices(blocks, k=len(blocks)))[2]
            for size, blocks in strata
        )
        / n
    )


def composition():
    full = families()
    common = {d: [b for b in bs if b[0] and b[2]] for d, bs in full.items()}
    strata = [(totals(bs)[2], bs) for bs in common.values()]
    rng = random.Random(SEED)
    cuts = quantiles(
        (draw(strata, rng) for _ in range(DRAWS)), n=40, method="inclusive"
    )
    result = []
    for d in (*DBS, "all"):
        for mode, source in (
            ("original", full),
            ("common", common),
            ("weighted", common),
        ):
            bs = (
                source[d]
                if d != "all"
                else [b for group in source.values() for b in group]
            )
            nr, dr, nl, dl = totals(bs)
            early, later = 100 * dr / nr, 100 * dl / nl
            if mode == "weighted":
                early, later, _ = standardized(bs)
            ci = mode == "weighted" and d == "all"
            result.append(
                dict(
                    dataset=d,
                    mode=mode,
                    families=len(bs),
                    repeated=nr,
                    strict_repeated=dr,
                    later=nl,
                    strict_later=dl,
                    repeated_pct=round(early, 4),
                    later_pct=round(later, 4),
                    gap_pp=round(later - early, 4),
                    low_pp=round(cuts[0], 4) if ci else "",
                    high_pp=round(cuts[-1], 4) if ci else "",
                )
            )
    return result


def decision(question, policy):
    first = question[0]
    ref = first["effective_id"]
    if policy == "r1":
        return first["d1"]
    if policy != "refuse_all" and ref != "0":
        threshold = {"at_least_two": 2, "all_three": 3}[policy]
        if sum(r["effective_id"] == ref for r in question) >= threshold:
            return first["d1"]
    return "missed" if first["answerable"] == "1" else DECLINE


def utility(counts, penalty, miss_cost=0):
    n = counts.total()
    good = counts[HIT] + counts[DECLINE]
    bad = n - good - counts["missed"]
    return percent(good - penalty * bad - miss_cost * counts["missed"], n)


def selection(panels):
    risk, scores = [], []
    for db, questions in panels.items():
        n = len(questions)
        answerable = sum(q[0]["answerable"] == "1" for q in questions)
        for policy in POLICIES:
            c = Counter(decision(q, policy) for q in questions)
            completed = c[HIT] + c["wrong_result"] + c["unanswerable_attempt"]
            attempts = completed + c["sql_error"]
            errors = attempts - c[HIT] + c["invalid"]
            reps = {"r1": 1, "refuse_all": 0}.get(policy, 3)
            usd = sum(Decimal(r["usd"]) for q in questions for r in q[:reps])
            risk.append(
                dict(
                    dataset=db,
                    policy=policy,
                    n=n,
                    answerable=answerable,
                    matches=c[HIT],
                    missed=c["missed"],
                    correct_refusals=c[DECLINE],
                    attempted_unanswerable=n - answerable - c[DECLINE],
                    sql_errors=c["sql_error"],
                    invalid=c["invalid"],
                    attempts=attempts,
                    completed=completed,
                    ex_pct=percent(c[HIT], answerable),
                    attempt_pct=percent(attempts, n),
                    attempt_precision_pct=percent(c[HIT], attempts),
                    attempt_risk_pct=percent(attempts - c[HIT], attempts),
                    coverage_pct=percent(completed, n),
                    precision_pct=percent(c[HIT], completed),
                    risk_pct=percent(completed - c[HIT], completed),
                    calls=n * reps,
                    usd=f"{usd:.6f}",
                    break_even=round(
                        (c[HIT] + c[DECLINE] - (n - answerable)) / errors, 4
                    )
                    if errors
                    else None,
                )
            )
            for cost in COSTS:
                scores.append(
                    dict(
                        dataset=db,
                        policy=policy,
                        miss_cost=cost,
                        **{f"p{p}": utility(c, p, cost) for p in PENALTIES},
                        p_inf="-inf" if errors else utility(c, 0, cost),
                    )
                )
    return risk, scores


def development_overlap(panels):
    manifest = json.loads(
        (ROOT / "experiments/2026-12-21-samples/samples.json").read_bytes()
    )
    counts = []
    for db, panel in panels.items():
        name = "ehrsql" if db == "mimic_iv" else db
        indices = positions(
            name,
            [
                "answerable" if q[0]["answerable"] == "1" else "unanswerable"
                for q in panel
            ],
        )
        if (
            sha(json.dumps(indices, separators=(",", ":")).encode())
            != manifest[name]["sample_sha256"]
        ):
            raise ValueError("Development selection drift")
        families = {
            i: q[0]["family"] for i, q in enumerate(panel) if q[0]["answerable"] == "1"
        }
        seen = {family for i, family in families.items() if i in indices}
        rest = [family for i, family in families.items() if i not in indices]
        overlap = sum(family in seen for family in rest)
        counts.append(
            dict(
                dataset=db,
                sampled_families=len(seen),
                remaining_answerable=len(rest),
                seen_family=overlap,
                unseen_family=len(rest) - overlap,
                other_families=len(set(rest) - seen),
                seen_pct=percent(overlap, len(rest)),
            )
        )
    return counts


def baseline():
    verify_inputs()
    panels = dict(groups((RUNS / "outcomes.csv").read_bytes()))
    risk, scores = selection(panels)
    return {
        "composition.csv": csv_bytes(composition()),
        "development.csv": csv_bytes(development_overlap(panels)),
        "risk.csv": csv_bytes(risk),
        "risk.svg": plot(csv_bytes(risk)),
        "utility.csv": csv_bytes(scores),
    }


def witnesses(row):
    """Return a strict scenario set only for complete eligible observations."""
    if row["original"] not in {"eligible", "drift", "failure", "partial"}:
        raise ValueError("Unexpected control")
    states = {s: row[s] for s in SCENARIOS}
    if row["original"] != "eligible":
        if any(states.values()):
            raise ValueError("Intervention despite failed control")
        return None
    if (
        set(states.values())
        - set(DETAILS)
        - {"same", "normalized", "format", "failure", "unstable"}
    ):
        raise ValueError("Missing or unexpected scenario")
    if set(states.values()) & {"failure", "unstable"}:
        return None
    return {
        s
        for s, v in states.items()
        if s != "upper" and v in DETAILS and v not in {"empty_null", "numeric_close"}
    }


def original_pairs():
    cases, pairs = group_cases((ROBUST / "pairs.csv").read_bytes())
    for code, c in cases.items():
        if c["eligible"]:
            row = {s: v["detail"] or v["state"] for s, v in pairs[code].items()}
            yield (
                (c["dataset"], c["ordinal"]),
                witnesses(dict(original="eligible", **row)),
            )


def checked_labels(data, expected):
    result = {}
    for r in rows(data):
        key = (r["dataset"], r["ordinal"]), r["arm"]
        if key in result or key not in expected:
            raise ValueError("Unexpected or repeated row")
        result[key] = r["original"], witnesses(r)
    if result.keys() != expected:
        raise ValueError("Incomplete replay")
    return result


def overlap(triples):
    return dict(
        n=len(triples),
        r1=sum(bool(a) for a, _, _ in triples),
        r2=sum(bool(b) for _, b, _ in triples),
        r3=sum(bool(c) for _, _, c in triples),
        any_run=sum(bool(a | b | c) for a, b, c in triples),
        all_runs=sum(bool(a and b and c) for a, b, c in triples),
        common_scenario=sum(bool(a & b & c) for a, b, c in triples),
    )


def retained(db, common, panel, ballots):
    """Condition on the complete triples only after voting on original results."""
    counts = Counter()
    n = sum(map(bool, common.values()))
    for key, scenes in common.items():
        for rule, status in decisions(panel[key], ballots[key]).items():
            counts[rule, bool(scenes)] += status in {HIT, "wrong_result"}
    for rule in ("r1", "text2", "text3", "result2", "result3"):
        yield dict(
            dataset=db,
            policy=rule,
            persistent=n,
            accepted_persistent=counts[rule, True],
            other=len(common) - n,
            accepted_other=counts[rule, False],
        )


def replay_tables(data, votes=None):
    r1 = dict(original_pairs())
    panel = {
        (db, q[0]["ordinal"]): q
        for db, qs in groups((RUNS / "outcomes.csv").read_bytes())
        for q in qs
    }
    repeated = {k for k in r1 if all(r["d1"] == HIT for r in panel[k])}
    mini = {
        (r["dataset"], r["ordinal"])
        for r in rows((MINI / "outcomes.csv").read_bytes())
        if r["dataset"] in DBS and r["d1"] == HIT
    }
    expected = {(k, arm) for k in repeated for arm in ("r2", "r3")} | {
        (k, "mini") for k in mini
    }
    results = checked_labels(data, expected)
    ballots = (
        {(r["dataset"], r["ordinal"]): r for r in rows(votes)}
        if votes is not None
        else None
    )
    controls, persist, cross, shared, accepted = [], [], [], [], []
    for db in (*DBS, "all"):

        def subset(keys, db=db):
            return {k for k in keys if db == "all" or k[0] == db}

        for arm in ("r2", "r3", "mini"):
            selected = [
                results[k, arm] for k in subset(mini if arm == "mini" else repeated)
            ]
            counts = Counter(c for c, _ in selected)
            complete = [v for _, v in selected if v is not None]
            controls.append(
                dict(
                    dataset=db,
                    arm=arm,
                    n=len(selected),
                    partial=counts["partial"],
                    drift=counts["drift"],
                    failure=counts["failure"],
                    eligible=counts["eligible"],
                    incomplete=counts["eligible"] - len(complete),
                    complete=len(complete),
                    strict=sum(map(bool, complete)),
                )
            )
        triples = {
            k: (r1[k], results[k, "r2"][1], results[k, "r3"][1])
            for k in subset(repeated)
        }
        for mode in ("all", "distinct_sql"):
            selected = {
                k: t
                for k, t in triples.items()
                if mode == "all" or len({r["effective_id"] for r in panel[k]}) == 3
            }
            complete = [t for t in selected.values() if None not in t]
            persist.append(
                dict(
                    dataset=db, subset=mode, original=len(selected), **overlap(complete)
                )
            )
        matched = {
            k for k in subset(mini & set(r1)) if results[k, "mini"][1] is not None
        }
        # Additional descriptive intersection, after examining the three-run replay.
        for model in ("luna", "luna_and_mini"):
            common = {
                k: a & b & c
                for k, (a, b, c) in triples.items()
                if None not in (a, b, c)
            }
            if model == "luna" and ballots is not None:
                accepted.extend(retained(db, common, panel, ballots))
            if model == "luna_and_mini":
                common = {
                    k: v & results[k, "mini"][1]
                    for k, v in common.items()
                    if k in matched
                }
            shared.append(
                dict(
                    dataset=db,
                    models=model,
                    complete=len(common),
                    shared=sum(map(bool, common.values())),
                    families_with_shared=len(
                        {(k[0], panel[k][0]["family"]) for k, v in common.items() if v}
                    ),
                    **{
                        s: sum(s in v for v in common.values())
                        for s in SCENARIOS
                        if s != "upper"
                    },
                )
            )
        a = {k for k in matched if r1[k]}
        b = {k for k in matched if results[k, "mini"][1]}
        cross.append(
            dict(
                dataset=db,
                matched=len(matched),
                families=len({(k[0], panel[k][0]["family"]) for k in matched}),
                luna_only=len(a - b),
                mini_only=len(b - a),
                both=len(a & b),
                neither=len(matched - (a | b)),
                common_scenario=sum(bool(r1[k] & results[k, "mini"][1]) for k in a & b),
            )
        )
    return {
        "controls.csv": csv_bytes(controls),
        "persistence.csv": csv_bytes(persist),
        "models.csv": csv_bytes(cross),
        "shared.csv": csv_bytes(shared),
        **({"retained.csv": csv_bytes(accepted)} if accepted else {}),
    }


def tables():
    votes = (STUDY / "votes.csv").read_bytes()
    return {
        **baseline(),
        "mini-plan.csv": replication_plan(),
        **contrasts(votes, utility),
        **replay_tables((STUDY / "labels.csv").read_bytes(), votes),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="Create tables in an unpublished study only",
    )
    args = parser.parse_args()
    if not args.write:
        for line in (STUDY / "results.sha256").read_text().splitlines():
            expected, name = line.split(maxsplit=1)
            if sha((ROOT / name).read_bytes()) != expected:
                raise ValueError(f"Changed result: {name}")
    files = tables()
    for name, data in files.items():
        path = STUDY / name
        if args.write:
            with path.open("xb") as stream:
                stream.write(data)
        if path.read_bytes() != data:
            raise ValueError(name)
        print(name, "verified")


if __name__ == "__main__":
    main()
