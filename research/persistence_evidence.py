"""Export categorical evidence only. Do not include questions, SQL, or actual values."""

import argparse
from pathlib import Path
import json
from healthbench.database import execute
from healthbench.prepare import digest
from healthbench.run import read
from .transfer import REF, DATA, HASH, norm
from .robust_prepare import SOURCES
from .persistence_replay import select
from .persistence_tables import STUDY, verify_inputs
from .persistence_probes import (
    inspect_pair,
    same,
    ranked_rows,
    without_nulls,
    reversed_sequence,
)
from .audit_tables import RUNS, rows, ROOT
from .tables import csv_bytes


def family_map():
    if (
        digest(REF)
        != "9d6bd4d6cadb50975c1aabf0d1dfb9c183ed391dcf086d7c9958dec95ac46ccb"
    ):
        raise ValueError("Template source drift")
    ann = {r["id"]: r["template"] for r in read(REF)}
    index = {"mimic_iv": [ann[q["id"]] for q in read(REF.parent / "data.json")["data"]]}
    for db in ("eicu", "mimic_iii"):
        name = f"dataset/ehrsql/{db}/test.json"
        if digest(DATA / name) != HASH[name]:
            raise ValueError("Changed split")
        index[db] = [r.get("q_tag") for r in read(DATA / name)]
    local = {}
    for r in rows((RUNS / "outcomes.csv").read_bytes()):
        if r["answerable"] != "1" or r["rep"] != "1":
            continue
        db = r["dataset"]
        t = norm(index[db][int(r["ordinal"]) - 1])
        if not t or local.setdefault((db, int(r["family"])), t) != t:
            raise ValueError("Family drift")
    ids = {t: i for i, t in enumerate(sorted(set(local.values())), 1)}
    return csv_bytes(
        [
            dict(dataset=db, family=f, template=ids[tag])
            for (db, f), tag in sorted(local.items())
        ]
    )


def position_trials(db, i, scene, query, observed, path):
    def hits(sql):
        result = execute(path, sql, 30 if db == "mimic_iv" else 60)
        return sum(same(result, list(map(tuple, a))) for a in observed[1:])

    record = dict(
        dataset=db,
        ordinal=i,
        scenario=scene,
        tie=hits(ranked_rows(query, keep_clock=True)),
        rank=hits(ranked_rows(query)),
    )
    if db == "eicu":
        return dict(**record, filtered="", filtered_tie="", filtered_rank="")
    filtered = without_nulls(query)
    return dict(
        **record,
        filtered=hits(filtered),
        filtered_tie=hits(ranked_rows(filtered, keep_clock=True)),
        filtered_rank=hits(ranked_rows(filtered)),
    )


def probe(private, folder):
    reviewed = {
        (r["dataset"], r["ordinal"]): r["mechanism"]
        for r in rows((STUDY / "review.csv").read_bytes())
    }
    keys, _ = select()
    if reviewed.keys() != keys.keys():
        raise ValueError("Wrong questions")
    verified = {}
    out = []
    trials = []
    for case in private:
        d, i = k = case["dataset"], str(case["ordinal"])
        answers = case["results"]
        if set(answers) != {"original", *keys[k]}:
            raise ValueError("Missing witness")
        raw = answers["original"]
        if reviewed[k] == "position":
            trials.append(
                position_trials(d, i, "original", case["queries"][0], raw, SOURCES[d])
            )
        if reviewed[k] == "sequence":
            query = reversed_sequence(case["queries"][0])
            if not same(execute(SOURCES[d], query, 60), list(map(tuple, raw[0]))):
                raise ValueError("Sequence diagnostic also changed control")
        for s in keys[k]:
            if (d, s) not in verified:
                path = folder / f"{d}-{s}.sqlite"
                receipt = read(folder / f"{d}-{s}.json")
                if (
                    digest(path) != receipt["sha256"]
                    or digest(SOURCES[d]) != receipt["source"]
                ):
                    raise ValueError("Scenario drift")
                verified[d, s] = path
            if reviewed[k] == "position":
                trials.append(
                    position_trials(
                        d, i, s, case["queries"][0], answers[s], verified[d, s]
                    )
                )
            obs = [[tuple(r) for r in val] for val in answers[s]]
            ref, *pred = obs

            def run(q, d=d, s=s):
                return execute(verified[d, s], q, 30 if d == "mimic_iv" else 60)

            label, count = inspect_pair(reviewed[k], s, case["queries"], obs, run)
            changes = [
                int(not same(list(map(tuple, before)), now))
                for before, now in zip(raw, obs, strict=True)
            ]
            out.append(
                dict(
                    dataset=d,
                    ordinal=i,
                    scenario=s,
                    probe=label,
                    checks_met=count,
                    ref_changed=changes[0],
                    r1_changed=changes[1],
                    r2_changed=changes[2],
                    r3_changed=changes[3],
                    same_predictions=int(all(same(pred[0], x) for x in pred[1:])),
                )
            )
    if (
        len(private) != len(keys)
        or {(c["dataset"], str(c["ordinal"])) for c in private} != keys.keys()
    ):
        raise ValueError("Incomplete replay")
    return csv_bytes(out), csv_bytes(trials)


def export(out, folder):
    verify_inputs()
    if not out.resolve().is_relative_to((ROOT / "runs").resolve()):
        raise ValueError("Use a private replay under runs/")
    probes, trials = probe(json.loads((out / "PRIVATE.json").read_bytes()), folder)
    data = {"families.csv": family_map(), "probes.csv": probes, "positions.csv": trials}
    for name, content in data.items():
        with (out / name).open("xb") as f:
            f.write(content)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", type=Path, default=ROOT / "runs/audit-rq3-20261222")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    export(args.out, args.folder)
