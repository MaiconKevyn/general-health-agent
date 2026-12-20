"""Build a restricted cache of prevalidated inputs and independent synthetic copies."""

import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from healthbench.run import save, freeze, read
from healthbench.prepare import digest, EHR, ROOT
from .robust_instances import SCENARIOS, build
from .semantic import read_inputs, check
from .semantic_tables import DBS, STUDY, rows, verify
from .transfer import DATA

PLAN = ROOT / "experiments/2026-12-20-robustness"
SOURCES = {d: (EHR if d == "mimic_iv" else DATA) / (d + ".sqlite") for d in DBS}


def checked(out):
    out = out.resolve()
    if (
        not out.is_relative_to((ROOT / "runs").resolve())
        or out == (ROOT / "runs").resolve()
    ):
        raise ValueError("Use a private folder under runs/")
    for line in (PLAN / "inputs.sha256").read_text().splitlines():
        h, name = line.split(maxsplit=1)
        if digest(ROOT / name) != h:
            raise ValueError(name)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    freeze(out / "inputs.json", {"hash": digest(PLAN / "inputs.sha256")})
    return out


def prepare(out):
    out = checked(out)
    check("preflight.sha256")
    verify()
    selected = {d: [] for d in DBS}
    for job, r in zip(
        read_inputs(), rows((STUDY / "cases.csv").read_bytes()), strict=True
    ):
        c, i, status, _, pred, post, _, h = job
        d = c.db.stem
        if (d, str(i), status) != (
            r["dataset"],
            r["ordinal"],
            r["status"],
        ) or c.db.resolve() != SOURCES[d].resolve():
            raise ValueError("Case mismatch")
        if status != "correct_sql":
            continue
        if r["replay"] != "stable":
            raise ValueError("Previously unstable hit")
        selected[d].append(
            dict(
                case=r["case"],
                gold=post(c.gold),
                sql=post(pred["sql"]),
                answer=c.answer,
                answer_hash=h,
                full=int(r["full"]),
            )
        )
    for d, group in selected.items():
        freeze(out / f"{d}.json", group)
        print(d, len(group), flush=True)

    def instance(job):
        d, s = job
        source = SOURCES[d]
        target = out / f"{d}-{s}.sqlite"
        receipt = target.with_suffix(".json")
        if receipt.exists():
            record = read(receipt)
            if digest(target) != record["sha256"] or digest(source) != record["source"]:
                raise ValueError("Changed instance")
            return
        temp = target.with_suffix(".part")
        if temp.exists():
            raise ValueError("Use a fresh output directory")
        initial = digest(source)
        changes = build(source, temp, d, s)
        if digest(source) != initial:
            raise ValueError("Source drift")
        temp.rename(target)
        save(
            receipt,
            dict(
                rows=sum(changes.values()),
                changes=changes,
                sha256=digest(target),
                source=initial,
            ),
        )
        print(d, s, sum(changes.values()), flush=True)

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(instance, [(d, s) for s in SCENARIOS for d in DBS]))
    freeze(out / "prepared.json", {d: digest(out / f"{d}.json") for d in DBS})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    prepare(p.parse_args().out)
