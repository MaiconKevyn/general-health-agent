"""Read-only DuckDB compilation and local G.1 revisions. No reference data."""

from pathlib import Path
import threading
import time

from healthbench import g1
from healthbench.linking import column_owners
from healthbench.prepare import digest
from healthbench.run import freeze, read
from . import g1 as run
from . import qwen400 as base
from . import sihrd9 as sih
from . import sihrd9_score as scoring


def check(db, sql, allowed=sih.TABLES):
    import duckdb

    deadline = time.monotonic() + 5
    timer = threading.Timer(5, db.interrupt)
    timer.start()
    try:
        scoring.validate(db, sql, allowed, series=True)
        db.execute("EXPLAIN " + sql).fetchone()
    except (
        duckdb.BinderException,
        duckdb.ParserException,
        duckdb.CatalogException,
    ) as exc:
        return g1.error(exc)
    except (duckdb.Error, ValueError):
        return g1.Check("blocked")
    finally:
        timer.cancel()
        timer.join()
    return g1.Check("ok" if time.monotonic() <= deadline else "blocked")


def config(out):
    return dict(
        initial=digest(out / "first_hashes.json"),
        review=digest(Path(g1.__file__)),
        owners=digest(Path(column_owners.__file__)),
        adapter=digest(Path(__file__)),
    )


def repair(out, db_path, cases):
    client = run.local_client()
    freeze(out / "repair.json", config(out))
    prompts = run.inputs(out, cases)
    revisions = out / "revisions"
    final = out / "decisions"
    for folder in (revisions, final):
        folder.mkdir(exist_ok=True)
    with sih.connect(db_path) as db:
        for step, i in enumerate(base.schedule(cases), 1):
            name = f"{i}.json"
            if (final / name).exists():
                continue
            first = run.request(None, prompts[i], out / "initial" / name)
            t = time.monotonic()
            decision = g1.review(
                out / "catalog.sqlite",
                first,
                prompts[i],
                lambda sql: check(db, sql),
                lambda prompt, path=revisions / name: run.request(client, prompt, path),
            )
            freeze(
                final / name,
                dict(**decision, position=i, elapsed_s=round(time.monotonic() - t, 6)),
            )
            print(
                step,
                decision["initial_check"]["status"],
                decision["final_check"]["status"],
                flush=True,
            )
    run.pilot.check_model()
    freeze(out / "final_hashes.json", snapshot(out, cases))


def snapshot(out, cases):
    if read(out / "repair.json") != config(out):
        raise ValueError("Changed repair settings")
    decisions = run.receipt(out / "decisions")
    revisions = run.receipt(out / "revisions")
    if set(decisions) != {f"{i}.json" for i in range(len(cases))}:
        raise ValueError("Incomplete decisions")
    expected = set()
    for i in range(len(cases)):
        name = f"{i}.json"
        d = read(out / "decisions" / name)
        if d["position"] != i or d["revised"] != (
            d["initial_check"]["status"] == "error"
        ):
            raise ValueError("Invalid decision")
        if d["revised"]:
            expected.add(name)
        elif d["sql"] and d["sql"] != d["initial_sql"]:
            raise ValueError("Unsolicited change")
        if bool(d["sql"]) != (d["final_check"]["status"] == "ok"):
            raise ValueError("Unchecked query")
    if set(revisions) != expected:
        raise ValueError("Mismatched revision files")
    return dict(decisions=decisions, revisions=revisions)
