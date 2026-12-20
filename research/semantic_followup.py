"""Targeted retrospective diagnostics, deliberately separate from the agent."""

import argparse
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from healthbench.database import execute
from healthbench.prepare import EHR
from healthbench.run import read, save
from .semantic import DBS, OUT, check, shape
from .semantic_probes import DAYS, records, key, shifted
from .transfer import DATA

CODES = dict(zip(DBS, "vem", strict=True))
CALENDAR = {
    "v441",
    "v442",
    "v450",
    "v512",
    "v516",
    "e561",
    "e586",
    "e621",
    "m569",
    "m588",
    "m604",
}
BOUND = {"m656", "e541"}
DURATIONS = {"e46", "e48", "e135", "m414"}


def code(r):
    return CODES[r["dataset"]] + str(r["ordinal"])


def intervention(k, sql):
    if k == "e541":
        changed, n = re.subn(
            r"and\s+\(hospitaldischargetime is null or hospitaldischargetime >= '[^']+'\)",
            "",
            sql,
        )
    else:
        if k == "m656":
            clause = r"\1 <= datetime('2105-12-31 23:59:00', '-1 year')"
        else:
            year = 2100 if k.startswith("v") else 2105
            a, b = f"{year - 1}-01-01", f"{year}-01-01"
            if k == "v512":
                a, b = "2099-10-01", "2099-11-01"
            elif k == "v516":
                a, b = "2100-11-01", "2100-12-01"
            clause = rf"\1 >= '{a}' AND \1 < '{b}'"
        changed, n = re.subn(
            r"([\w.]+)\s*>=\s*(?:datetime\('[^']+',\s*'-1 (?:month|year)'\)|'2104-12-31 23:59:00')\s+and\s+\1\s*<=?\s*'21\d\d-12-31 23:59:00'",
            clause,
            sql,
            flags=re.I,
        )
    if n != 1:
        raise ValueError(k)
    return changed


def main(out):
    check("followup.sha256")
    rows = records(out)
    audit = {}
    for d in DBS:
        db = EHR / "mimic_iv.sqlite" if d == "mimic_iv" else DATA / (d + ".sqlite")
        sub = [r for r in rows if r["dataset"] == d]
        for r in sub:
            k = code(r)
            if k in CALENDAR | BOUND:
                new = execute(db, intervention(k, r["sql"]))
                audit[k] = dict(test="window", match=int(shape(new) == r["gold_shape"]))
            if k in DURATIONS:
                x, y = [execute(db, r[f]) for f in ("gold", "sql")]
                close = (
                    len(x) == len(y) == len(x[0]) == len(y[0]) == 1
                    and abs(float(x[0][0]) - float(y[0][0])) <= 1e-6
                )
                audit[k] = dict(test="tolerance", match=int(close))
        for days in DAYS:
            results = read(out / f"{d}-{days}.json")["results"]
            with TemporaryDirectory(dir=out) as tmp:
                file = Path(tmp) / "copy.sqlite"
                shifted(db, file, days)
                for r in sub:
                    if results.get(key(r)) not in ("flip", "different"):
                        continue
                    a, b = [shape(execute(file, r[k], 60)) for k in ("gold", "sql")]
                    audit.setdefault(code(r), dict(test="witness"))[str(days)] = (
                        a + "->" + b
                    )
    save(out / "followup.json", audit)
    print(audit)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=OUT)
    main(p.parse_args().out)
