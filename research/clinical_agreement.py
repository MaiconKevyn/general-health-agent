"""Coordinator-only validation, orientation and nominal agreement before adjudication."""

import argparse
from collections import Counter
import json
from pathlib import Path

from .clinical_review import (
    FIELDS,
    MANIFEST,
    OPTIONS,
    TEXT,
    VERSION,
    dump,
    issue,
    private_dir,
    sha,
    source,
)


def read(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate key in document")
        return dict(pairs)

    return json.loads(path.read_text(), object_pairs_hook=unique)


def validate(doc, packet, mapping):
    if (
        doc.get("packet") != packet
        or doc.get("kind") != "final"
        or doc.get("version") != VERSION
    ):
        raise ValueError("Expected final response from the assigned reviewer")
    if set(doc["answers"]) != set(mapping):
        raise ValueError("Missing or extra cases")
    result = {}
    for token, info in mapping.items():
        answer = doc["answers"][token]
        if (
            set(answer) != set(FIELDS + TEXT + ("revealed",))
            or answer["revealed"] is not True
        ):
            raise ValueError(f"Missing or unexpected fields in {token}")
        for k in FIELDS:
            choices = OPTIONS["adequacy" if k in ("A", "B") else k]
            if answer[k] not in choices:
                raise ValueError(f"Invalid {k} in {token}")
        if any(
            not isinstance(answer[k], str)
            or len(answer[k].strip()) < 10
            or len(answer[k]) > 1600
            for k in TEXT
        ):
            raise ValueError(f"Missing rationale in {token}")
        ref = info["reference"]
        if ref not in {"A", "B"} or info["case"] in result:
            raise ValueError("Invalid allocation")
        result[info["case"]] = {
            **answer,
            "reference_side": ref,
            "reference": answer[ref],
            "candidate": answer["B" if ref == "A" else "A"],
            "group": info["group"],
        }
    return result


def verdict(a):
    return {
        ("yes", "yes"): "both",
        ("yes", "no"): "reference_only",
        ("no", "yes"): "candidate_only",
        ("no", "no"): "neither",
    }.get((a["reference"], a["candidate"]), "uncertain")


def agreement(pairs):
    n = len(pairs)
    if not n:
        return {"n": 0, "matches": 0, "agreement": None, "kappa": None, "matrix": {}}
    left, right = map(Counter, zip(*pairs, strict=True))
    equal = sum(a == b for a, b in pairs)
    expected = sum(left[k] * right[k] for k in left)
    return dict(
        n=n,
        matches=equal,
        agreement=equal / n,
        kappa=(equal * n - expected) / (n * n - expected)
        if expected != n * n
        else None,
        matrix={k: dict(Counter(b for a, b in pairs if a == k)) for k in sorted(left)},
    )


def compare(first, second):
    if first.keys() != second.keys() or not first:
        raise ValueError("Unpaired reviews")
    flagged = {}
    retained = []
    for k, a in first.items():
        b = second[k]
        if a["group"] != b["group"] or a["reference_side"] == b["reference_side"]:
            raise ValueError("Incompatible keys")
        flags = [
            f
            for f in ("reference", "candidate", "effect", "clarity", "axis")
            if a[f] != b[f]
        ]
        if any(x["exposure"] == "yes" for x in (a, b)):
            flags.append("exposure")
        else:
            retained.append(k)
        if any(verdict(x) == "uncertain" or x["confidence"] == "low" for x in (a, b)):
            flags.append("uncertainty")
        if flags:
            flagged[k] = flags

    def stats(keys):
        return agreement([(verdict(first[k]), verdict(second[k])) for k in keys])

    return dict(
        primary=stats(first),
        without_exposure=stats(retained),
        by_group={
            g: stats([k for k in first if first[k]["group"] == g])
            for g in sorted({x["group"] for x in first.values()})
        },
        pending=flagged,
    )


def load_answers(folder, files):
    key = read(folder / "PRIVATE-key.json")
    if (
        key["version"] != VERSION
        or key["manifest"] != MANIFEST
        or set(key["files"]) != set(files)
    ):
        raise ValueError("Wrong review round")
    result = {}
    for role, path in files.items():
        entry = key["files"][role]
        if sha(folder / f"{role}.html") != entry["sha256"]:
            raise ValueError("Form has changed")
        packet = entry["packet"]
        result[role] = validate(read(path), packet, key["packets"][packet])
    return result


def run(folder, r1, r2, out):
    reviews = load_answers(folder, {"R1": r1, "R2": r2})
    report = compare(reviews["R1"], reviews["R2"])
    cases = source()
    if reviews["R1"].keys() != cases.keys() or any(
        reviews["R1"][k]["group"] != c["group"] for k, c in cases.items()
    ):
        raise ValueError("Unexpected case list")
    out = private_dir(out)
    report["inputs"] = {
        "R1": sha(r1),
        "R2": sha(r2),
        "key": sha(folder / "PRIVATE-key.json"),
    }
    dump(out / "PRIVATE-agreement.json", report)
    dump(out / "PRIVATE-reviews.json", reviews)
    if report["pending"]:
        issue(out / "third", {k: cases[k] for k in report["pending"]}, ["R3"])
    print(
        f"Paired {len(cases)} reviews. Pending independent adjudication: {len(report['pending'])}."
    )


def resolve(reviews, third):
    pending = compare(reviews["R1"], reviews["R2"])["pending"]
    if set(third) != set(pending):
        raise ValueError("Third review must cover precisely the flagged cases")
    decisions = {}
    for code in reviews["R1"]:
        ballots = [reviews[r][code] for r in ("R1", "R2")]
        if code in pending:
            if third[code]["group"] != ballots[0]["group"]:
                raise ValueError("Incorrect third review key")
            ballots.append(third[code])
        votes = Counter(verdict(a) for a in ballots if a["exposure"] == "no")
        decisions[code] = next((v for v, n in votes.items() if n >= 2), "no_consensus")
    return decisions


def close(analysis, r3, out):
    reviews = read(analysis / "PRIVATE-reviews.json")
    report = read(analysis / "PRIVATE-agreement.json")
    check = compare(reviews["R1"], reviews["R2"])
    if any(report[k] != v for k, v in check.items()):
        raise ValueError("Initial agreement has changed")
    third = {}
    if report["pending"]:
        if r3 is None:
            raise ValueError("Missing third review")
        third = load_answers(analysis / "third", {"R3": r3})["R3"]
    elif r3 is not None:
        raise ValueError("No cases assigned for adjudication")
    decisions = resolve(reviews, third)
    out = private_dir(out)
    dump(
        out / "PRIVATE-final.json",
        dict(
            decisions=decisions,
            counts=dict(Counter(decisions.values())),
            third=third,
            agreement_sha256=sha(analysis / "PRIVATE-agreement.json"),
            r3_sha256=sha(r3) if r3 else None,
        ),
    )
    print(f"Closed {len(decisions)} cases. Results remain restricted.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(required=True)
    compare_cmd = sub.add_parser("compare")
    for name in ("folder", "r1", "r2", "out"):
        compare_cmd.add_argument("--" + name, type=Path, required=True)
    compare_cmd.set_defaults(handler=run)
    finish = sub.add_parser("close")
    finish.add_argument("--analysis", type=Path, required=True)
    finish.add_argument("--r3", type=Path)
    finish.add_argument("--out", type=Path, required=True)
    finish.set_defaults(handler=close)
    args = vars(p.parse_args())
    handler = args.pop("handler")
    handler(**args)
