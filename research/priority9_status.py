"""Read-only progress snapshot of the P9.1 journal. No model or SQL outputs."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import time


def snapshot(folder):
    path = (folder / "journal.sqlite").resolve()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")

        def event(kind, key):
            row = db.execute(
                "SELECT payload FROM events WHERE kind=? AND key=?", (kind, key)
            ).fetchone()
            return json.loads(row[0]) if row else None

        cfg = event("config", "r1")
        if not cfg or "p9" not in cfg:
            raise ValueError("Expected P9.1")
        counts = dict(db.execute("SELECT kind,count(*) FROM events GROUP BY kind"))
        calls = counts.get("call", 0)
        cost, priced, prep = db.execute("""SELECT sum(json_extract(payload,'$.usd')),
            count(json_extract(payload,'$.usd')), sum(key LIKE 'catalog/%')
            FROM events WHERE kind='call'""").fetchone()
        generation = event("complete", "generation")
        scored = event("complete", "scoring")
        phase = (
            "reported"
            if (folder / "summary.json").is_file() and scored
            else "scored"
            if scored
            else "scoring"
            if generation
            else "generating"
        )
        recoveries = [
            event("recovery", str(i)) for i in range(counts.get("recovery", 0))
        ]
        pending = db.execute("""SELECT count(*) FROM events i WHERE i.kind='intent' AND NOT EXISTS
                (SELECT 1 FROM events c WHERE c.kind='call' AND c.key=i.key)""").fetchone()[
            0
        ]
        arms = len(cfg["arms"])
        done = db.execute(
            """SELECT count(*) FROM
          (SELECT substr(key,1,instr(key,'/')-1) AS ds,substr(key,1,instr(key,'/')+
            instr(substr(key,instr(key,'/')+1),'/')) AS item,count(*) AS n
            FROM events WHERE kind='prediction' GROUP BY item)
          WHERE n=CASE WHEN ds IN ('ehrsql','eicu','mimic_iii') THEN ? ELSE ? END""",
            (arms - 2, arms),
        ).fetchone()[0]
        return dict(
            phase=phase,
            model=cfg["model"],
            workers=cfg["p9"]["workers"],
            elapsed_s=round(time.time() - event("start", "0")),
            total_questions=sum(map(len, cfg["positions"].values())),
            complete_questions=done,
            total_predictions=cfg["expected"]["predictions"],
            predictions=counts.get("prediction", 0),
            scores=counts.get("score", 0),
            calls=calls,
            catalog_calls=prep or 0,
            attempts=counts.get("attempt", 0),
            unconfirmed=pending,
            historical_timeouts=counts.get("attempt", 0) - calls - pending,
            reserved_usd=sum(float(r["reserve"]) for r in recoveries),
            remaining_timeout_retries=recoveries[1]["limit"] + 1 - len(recoveries)
            if len(recoveries) >= 2
            else 0,
            usd=round(cost or 0, 8) if calls == priced else None,
            budget_usd=float(cfg["p9"]["usd"]),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    print(json.dumps(snapshot(parser.parse_args().folder)))
