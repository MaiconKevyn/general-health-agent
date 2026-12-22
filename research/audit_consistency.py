"""Score the equal-budget voting rules from replay labels, without private files."""

from collections import Counter
from decimal import Decimal
from .semantic_tables import rows
from .tables import csv_bytes, percent
from .variability_tables import HIT, DECLINE, STUDY as RUNS, groups


def choose(codes, quorum):
    """Index of the first representative of a majority, independent of the gold."""
    for i, code in enumerate(codes):
        if code not in ("0", "error") and codes.count(code) >= quorum:
            return i
    return None


def decisions(question, record):
    if (record["dataset"], record["ordinal"]) != (
        question[0]["dataset"],
        question[0]["ordinal"],
    ):
        raise ValueError("Vote alignment")
    answerable = question[0]["answerable"] == "1"
    refusal = "missed" if answerable else DECLINE
    codes, text, statuses = [], [], []
    for j, r in enumerate(question, 1):
        code = record[f"id{j}"]
        status = record[f"status{j}"]
        if (code == "0") != (r["effective_id"] == "0"):
            raise ValueError("Recorded refusal changed")
        if code == "0":
            valid = {refusal}
        elif code == "error":
            valid = {"sql_error"}
        else:
            ids = set(codes) - {"0", "error"}
            if code not in ids and code != str(len(ids) + 1):
                raise ValueError("Unexpected result index")
            valid = {HIT, "wrong_result"} if answerable else {"unanswerable_attempt"}
        if status not in valid:
            raise ValueError("Invalid vote status")
        codes.append(code)
        text.append("error" if code == "error" else r["effective_id"])
        statuses.append(status)
    result = dict(r1=statuses[0])
    for kind, values in (("text", text), ("result", codes)):
        for quorum in (2, 3):
            choice = choose(values, quorum)
            result[kind + str(quorum)] = refusal if choice is None else statuses[choice]
    return result


def contrasts(data, utility):
    pool = iter(rows(data))
    result, drift = [], []
    for db, panel in groups((RUNS / "outcomes.csv").read_bytes()):
        votes = []
        transitions = {j: Counter() for j in range(1, 4)}
        for question in panel:
            record = next(pool, None)
            if not record:
                raise ValueError("Missing votes")
            votes.append(decisions(question, record))
            for j, old in enumerate(question, 1):
                new = record[f"status{j}"]
                transitions[j][old["d1"], new] += 1
        for j, counts in transitions.items():

            def count(key, counts=counts):
                return sum(n for (old, new), n in counts.items() if key(old, new))

            drift.append(
                dict(
                    dataset=db,
                    rep=j,
                    n=len(panel),
                    changed=count(lambda a, b: a != b),
                    sql_errors=count(lambda a, b: b == "sql_error"),
                    new_errors=count(
                        lambda a, b: a != "sql_error" and b == "sql_error"
                    ),
                    resolved_errors=count(
                        lambda a, b: a == "sql_error" and b != "sql_error"
                    ),
                    new_matches=count(lambda a, b: a != HIT and b == HIT),
                    lost_matches=count(lambda a, b: a == HIT and b != HIT),
                )
            )
        n = len(panel)
        ans = sum(q[0]["answerable"] == "1" for q in panel)
        for arm in votes[0]:
            c = Counter(v[arm] for v in votes)
            done = c[HIT] + c["wrong_result"] + c["unanswerable_attempt"]
            reps = 1 if arm == "r1" else 3
            usd = sum(Decimal(r["usd"]) for q in panel for r in q[:reps])

            def paired(before, arm=arm, votes=votes):
                return sum(v[before] != HIT and v[arm] == HIT for v in votes), sum(
                    v[before] == HIT and v[arm] != HIT for v in votes
                )

            gained, lost = paired("r1")
            more, less = (
                paired("text" + arm[-1]) if arm.startswith("result") else ("", "")
            )
            result.append(
                dict(
                    dataset=db,
                    policy=arm,
                    n=n,
                    answerable=ans,
                    matches=c[HIT],
                    gained_vs_r1=gained,
                    lost_vs_r1=lost,
                    gained_vs_text=more,
                    lost_vs_text=less,
                    ex_pct=percent(c[HIT], ans),
                    completed=done,
                    coverage_pct=percent(done, n),
                    precision_pct=percent(c[HIT], done),
                    risk_pct=percent(done - c[HIT], done),
                    missed=c["missed"],
                    sql_error=c["sql_error"],
                    correct_refusals=c[DECLINE],
                    attempted_unanswerable=n - ans - c[DECLINE],
                    rs10=utility(c, 10),
                    calls=n * reps,
                    usd=f"{usd:.6f}",
                )
            )
    if next(pool, None) is not None:
        raise ValueError("Extra votes")
    return {"consistency.csv": csv_bytes(result), "drift.csv": csv_bytes(drift)}
