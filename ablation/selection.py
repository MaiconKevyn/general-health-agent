"""Reuse D.1 and exact Luna requests for the full selected-v1 comparison."""

from collections import Counter
import json
import sqlite3
from types import SimpleNamespace

from .journal import fingerprint, response
from .replay import Journal, MODEL, REFUSED

ARMS = ("d1", "selected-draft", "selected-v1")


class Selection:
    """Read the two completed journals without exposing any scores to generation."""

    def __init__(self, prior, repair):
        self.prior = Journal(prior)
        self.identity = self.prior.identity
        self.extra = sqlite3.connect(
            (repair / "journal.sqlite").resolve().as_uri() + "?mode=ro",
            uri=True,
            check_same_thread=False,
        )
        cfg = self.get("config", "run")
        original = self.prior.payload("config", "r1")
        if (
            cfg["reuse"] != self.identity
            or cfg["model"] != MODEL
            or cfg["scope"] != "full"
            or cfg["sqlite"] != sqlite3.sqlite_version
            or original["model"] != MODEL
            or original["runtime"]["sqlite"] != sqlite3.sqlite_version
            or set(cfg["configs"]) != {"h10_nodoc", "repair", "cpt_noval"}
        ):
            raise ValueError("Incompatible sources for selection")
        self.positions = original["positions"]
        n = sum(map(len, self.positions.values()))
        for kind in ("prediction", "score"):
            count = self.extra.execute(
                "SELECT count(*) FROM events WHERE kind=?", (kind,)
            ).fetchone()[0]
            if count != 3 * n:
                raise ValueError("Incomplete supplemental run")
        self.supplement = fingerprint(cfg)
        self.drafts = {}

    def get(self, kind, key):
        row = self.extra.execute(
            "SELECT payload FROM events WHERE kind=? AND key=?", (kind, key)
        ).fetchone()
        return json.loads(row[0]) if row else None

    def baseline(self, scope):
        old = self.prior.payload("prediction", f"{scope}/d1")
        final = old["final"]
        return dict(
            sql=final["sql"],
            raw_sql=old["raw"].get("sql"),
            signal="invalid" if final["invalid"] else "archived",
            status="archived",
            calls=0,
            source=f"{scope}/d1",
        )

    def answered(self, scope, request):
        stage = f"{scope}/c3/0"
        key = f"{scope}/{fingerprint(request)}"
        if self.prior.matches(stage, request):
            source, record = stage, self.prior.payload("call", stage)
        else:
            source, record = "full-repair/" + key, self.get("call", key)
            if record is None:
                return None
        if not record or record["model"] != MODEL:
            raise ValueError("Missing or incompatible earlier response")
        return source, record

    def audit(self, jobs, agent):
        """Reconstruct primary requests offline before permitting any provider calls."""
        scopes = {f"{d}/{i}" for d, indexes in self.positions.items() for i in indexes}
        if {f"{d}/{i}" for d, i, _ in jobs} != scopes or len(jobs) != len(scopes):
            raise ValueError("Different population")
        counts = Counter()
        for name, i, case in jobs:
            scope = f"{name}/{i}"
            stage = f"{scope}/c3/0"
            draft = agent(name, case, "selected-draft")
            d1 = agent(name, case, "d1")
            evidence, _ = d1.evidence(case.question)
            capture = {}
            record = self.prior.payload("call", stage)

            def create(_capture=capture, _record=record, **request):
                _capture.update(request)
                return response(_record)

            recorder = SimpleNamespace(
                chat=SimpleNamespace(completions=SimpleNamespace(create=create))
            )
            raw = d1.generate(
                case.question, case.reference_time, evidence, client=recorder
            )
            if (
                not self.prior.matches(stage, capture)
                or d1.finish(raw).get("sql") != self.baseline(scope)["sql"]
            ):
                raise ValueError(f"Changed D.1 request or final SQL: {scope}")
            capture.clear()
            draft.generate(case.question, case.reference_time, None, client=recorder)
            match = self.answered(scope, capture)
            source = match[0] if match else None
            if (not evidence) != (source == stage):
                raise ValueError("Unexpected candidate removal")
            counts["c3" if source == stage else "full-repair" if source else "new"] += 1
            self.drafts[scope] = (fingerprint(capture), source)
        return dict(
            counts=dict(counts), manifest=fingerprint(sorted(self.drafts.items()))
        )

    def scored(self, scope):
        """Same question, SQL and invalid flag. Give D.1 priority across archives."""
        result = {}
        for db, historical in ((self.prior.db, True), (self.extra, False)):
            rows = db.execute(
                """SELECT p.payload, s.payload FROM events p JOIN events s
                ON s.key=p.key AND s.kind='score'
                WHERE p.kind='prediction' AND p.key>? AND p.key<?
                ORDER BY p.key=? DESC, p.key""",
                (scope + "/", scope + "0", scope + "/d1"),
            )
            for prediction, score in rows:
                p, s = json.loads(prediction), json.loads(score)
                if historical:
                    p = p["final"]
                    invalid = bool(p["invalid"])
                    s["refused"] = s["status"] in REFUSED
                else:
                    invalid = p["signal"] == "invalid"
                result.setdefault((p["sql"], invalid), s)
        return result
