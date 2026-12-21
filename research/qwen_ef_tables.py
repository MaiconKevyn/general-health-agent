"""Derive the two-model SIHRD9 matrix from public non-text outcomes only."""

from collections import Counter
import csv
from math import fsum
from pathlib import Path
from statistics import median

from . import discovery_tables as e, inference_tables as f, semantics_tables as h
from . import qwen400_tables as baseline, sample100
from .discovery_tables import LEVELS, OK, holm, mcnemar
from .tables import csv_bytes

STUDY = Path(__file__).resolve().parents[1] / "experiments/2026-12-21-qwen-ef"
ARMS = (*e.ARMS[1:], *f.NEW, *h.NEW)
ALL = ("d1", *ARMS)


def read_csv(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def controls():
    """Validate the full published history and join only on the original ordinal."""
    a, b, c = [read_csv(m.STUDY / "paired.csv") for m in (e, f, h)]
    for m, summary in (
        (e, e.metrics(a)),
        (f, f.metrics(b)[0]),
        (h, h.metrics(c)[0]),
    ):
        if csv_bytes(summary) != (m.STUDY / "metrics.csv").read_bytes():
            raise ValueError("Changed Luna controls")
    raw = read_csv(baseline.STUDY / "outcomes.csv")
    if (
        csv_bytes(baseline.summarize(raw))
        != (baseline.STUDY / "metrics.csv").read_bytes()
    ):
        raise ValueError("Changed Qwen controls")
    d1 = {int(r["position"]) + 1: r for r in raw if r["arm"] == "d1"}
    luna = {}
    for i, (x, y, z) in enumerate(zip(a, b, c, strict=True), 1):
        if d1[i]["level"] != x["level"]:
            raise ValueError("Control level mismatch")
        pair = x | y | z
        for arm in ALL:
            luna[i, arm] = dict(status=pair[arm], cm=pair[arm + "_cm"])
    return d1, luna


def selected(d1, n):
    if n == 100:
        levels = [d1[i]["level"] for i in sorted(d1)]
        return [i + 1 for i in sample100.positions("sihrd9", levels)]
    if n not in (50, 400):
        raise ValueError("Expected 50, 100 or 400 distinct pairs")
    levels = [[i for i in sorted(d1) if d1[i]["level"] == level] for level in LEVELS]
    return [i for group in zip(*levels, strict=True) for i in group][:n]


def align(rows):
    d1, luna = controls()
    q = {(int(r["pair"]), r["arm"]): r for r in rows}
    cohort = selected(d1, len(rows) // len(ARMS))
    if len(rows) != len(cohort) * len(ARMS) or set(q) != {
        (i, k) for i in cohort for k in ARMS
    }:
        raise ValueError("Expected distinct outcomes for each of 11 arms")
    for (i, _), r in q.items():
        if r["level"] != d1[i]["level"] or not 0 <= float(r["cm"]) <= 1:
            raise ValueError("Level or CM mismatch")
        if not r["status"].isascii() or not r["status"].isalpha():
            raise ValueError("Invalid status")
        if r["validation"] not in {
            "changed",
            "unchanged",
            "budget",
            "fallback",
            "skipped",
        }:
            raise ValueError("Invalid validation")
        if r["stop"] != "stop" and r["status"] != "invalid":
            raise ValueError("Accepted incomplete response")
        if r["status"] in {"abstained", "invalid"} and float(r["cm"]) != 0:
            raise ValueError("Unexpected CM")
        if int(r["input"]) >= 8192 or any(
            float(r[key]) < 0 for key in ("input", "output", "elapsed_s", "decode_s")
        ):
            raise ValueError("Invalid usage")
    q.update({(i, "d1"): d1[i] for i in cohort})
    return q, {key: luna[key] for key in q}


def hits(index, group, arm):
    return {i for i in group if index[i, arm]["status"] in OK}


def metrics(q, luna):
    results = []
    matrix = []
    for level in ("total", *LEVELS):
        group = [
            i
            for (i, a) in q
            if a == "d1" and (level == "total" or q[i, "d1"]["level"] == level)
        ]
        n = len(group)
        for arm in ALL:
            line = dict(level=level, arm=arm, n=n)
            for model, data in (("qwen", q), ("luna", luna)):
                items = [data[i, arm] for i in group]
                counts = Counter(r["status"] for r in items)
                ok = hits(data, group, arm)
                base = hits(data, group, "d1")
                ex = f"{100 * len(ok) / n:.2f}"
                cm = f"{100 * fsum(float(r['cm']) for r in items) / n:.6f}"
                delta = f"{100 * (len(ok) - len(base)) / n:.2f}"
                executed = len(ok) + counts["mismatch"]
                results.append(
                    dict(
                        level=level,
                        model=model,
                        arm=arm,
                        n=n,
                        accepted=len(ok),
                        ex_pct=ex,
                        exact=counts["exato"],
                        superset=counts["superset"],
                        series=counts["series"],
                        executed=executed,
                        mismatch=counts["mismatch"],
                        abstained=counts["abstained"],
                        failed=n - executed - counts["abstained"],
                        timeout=counts["timeout"],
                        cm_pct=cm,
                        gains=len(ok - base),
                        losses=len(base - ok),
                        delta_pp=delta,
                    )
                )
                for key, v in (
                    ("ex", ex),
                    ("cm", cm),
                    ("exact", counts["exato"]),
                    ("delta_pp", delta),
                ):
                    line[f"{model}_{key}"] = v
            local, remote = hits(q, group, arm), hits(luna, group, arm)
            matrix.append(
                dict(
                    **line,
                    qwen_minus_luna_pp=f"{100 * (len(local) - len(remote)) / n:.2f}",
                    both=len(local & remote),
                    only_qwen=len(local - remote),
                    only_luna=len(remote - local),
                    neither=n - len(local | remote),
                )
            )
    return results, matrix


def contrasts(q):
    out = []
    cohort = [i for i, a in q if a == "d1"]
    for control, arms in (("d1", ARMS), ("f3", h.NEW)):
        base = hits(q, cohort, control)
        pairs = {}
        for arm in arms:
            ok = hits(q, cohort, arm)
            pairs[arm] = len(ok - base), len(base - ok)
        p = {k: mcnemar(*pair) for k, pair in pairs.items()}
        adjusted = holm(p)
        for k, (g, lost) in pairs.items():
            out.append(
                dict(
                    arm=k,
                    control=control,
                    gains=g,
                    losses=lost,
                    delta_pp=f"{100 * (g - lost) / len(cohort):.2f}",
                    p=f"{p[k]:.9g}",
                    p_holm=f"{adjusted[k]:.9g}",
                )
            )
    return out


def usage(rows):
    result = []
    for arm in (*ARMS, "total"):
        items = [r for r in rows if arm == "total" or r["arm"] == arm]
        out = sum(int(r["output"]) for r in items)
        times = [float(r["elapsed_s"]) for r in items]
        seconds = fsum(float(r["decode_s"]) for r in items)
        result.append(
            dict(
                arm=arm,
                calls=len(items),
                input_tokens=sum(int(r["input"]) for r in items),
                output_tokens=out,
                max_prompt=max(int(r["input"]) for r in items),
                elapsed_s=f"{fsum(times):.3f}",
                median_s=f"{median(times):.3f}",
                decode_tokens_s=f"{out / seconds:.2f}" if seconds else "",
                changed=sum(r["validation"] == "changed" for r in items),
                reused=sum(int(r["reused"]) for r in items),
                truncated=sum(r["stop"] == "length" for r in items),
                invalid=sum(r["status"] == "invalid" for r in items),
            )
        )
    return result


def tables(rows):
    q, luna = align(rows)
    totals, matrix = metrics(q, luna)
    return dict(
        metrics=totals, matrix=matrix, contrasts=contrasts(q), usage=usage(rows)
    )


def publish(out, rows):
    derived = tables(rows)
    for k, data in dict(outcomes=rows, **derived).items():
        (out / f"{k}.csv").write_bytes(csv_bytes(data))
    verify(out)


def verify(directory=STUDY):
    derived = tables(read_csv(directory / "outcomes.csv"))
    for name, table in derived.items():
        if csv_bytes(table) != (directory / f"{name}.csv").read_bytes():
            raise ValueError(f"Changed {name}")
    n = derived["matrix"][0]["n"]
    print(f"Verified {n} questions per variant and {n * len(ARMS)} new generations.")
    for r in derived["matrix"][:12]:
        print(r["arm"], r["qwen_ex"], r["luna_ex"], r["qwen_delta_pp"])
    return derived


if __name__ == "__main__":
    verify()
