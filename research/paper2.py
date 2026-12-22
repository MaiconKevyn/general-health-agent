"""Paper 2. Keep the R1 arms and isolate evidence sources before retrieval."""

from functools import cached_property
import os
from pathlib import Path

from healthbench.linking import relations
from healthbench.prepare import digest
from healthbench.run import read
from research import ablation_plan as plan
from research.ablation_runner import evaluate, protocol
from research.ablation_runner.__main__ import main
from research.ablation_runner.arms import Question
from research.ablation_runner.context import Schema
from research.ablation_runner.store import fingerprint

SPEC = plan.SPEC.parent / "v2"
CONTROLS = {
    "h10_nodoc": ("h10", "H.10 sem documentação externa"),
    "h14_nodoc": ("h14", "H.14 sem documentação externa desde o rascunho"),
    "h14_noind": ("h14", "H.14 sem descrições induzidas desde o rascunho"),
}
GROUPS = {
    "RQ1": "a b b1 b2 c1 c2 c3 d1",
    "RQ2": "e1 e2 e3 e4 e5 f1 f2 f3 f4 f5 h1 h2 h4 h5 h9",
    "RQ3": "f6 h7 h8 h10 h10_nodoc h14_nodoc h14_noind",
    "RQ4": "g1 h3 h6 h11 h12 h13 h14 h15 h16 h17 h18 h19",
}
# RQ5 is a cross-dataset analysis of the same predictions.
OWNER = {a: rq for rq, group in GROUPS.items() for a in group.split()}
PAIRS = plan.read(SPEC / "contrasts.csv")
CORE = {r[k] for r in PAIRS for k in ("intervention", "control")}


class StudySchema(Schema):
    @cached_property
    def graph(self):
        # Observed relations do not depend on descriptions or their availability.
        with self.connect() as db:
            return relations.materialize(
                self.log.folder / "graphs", db, self.names, self.snapshot
            )

    @cached_property
    def nodoc(self):
        return RestrictedSchema(self, document={}, induced=self.induced)

    @cached_property
    def noind(self):
        return RestrictedSchema(self, document=self.document, induced={})


class RestrictedSchema(Schema):
    """Share only database evidence. Never copy a populated catalog or index."""

    def __init__(self, base, *, document, induced):
        self.path, self.snapshot, self.duck = base.path, base.snapshot, base.duck
        self.log, self.transport = base.log, base.transport
        self.mirror, self.ddl, self.dialect = base.mirror, base.ddl, base.dialect
        self.names, self.builder, self.profile = base.names, base.builder, base.profile
        self.document, self.induced = document, induced
        self.identity = fingerprint([base.scope, self.ddl, document, bool(induced)])
        self.base = base

    @property
    def graph(self):
        return self.base.graph


class Paper2(protocol.R1):
    name = "paper2-v2"
    arms = (*plan.ARMS, *CONTROLS)
    reuse = dict(plan.REUSE, h14_nodoc="h10_nodoc.raw")
    schema = StudySchema
    groups = {
        "core": CORE,
        **{
            rq: {
                r[k]
                for r in PAIRS
                if r["rq"] == rq
                for k in ("intervention", "control")
            }
            for rq in ("RQ1", "RQ2", "RQ3", "RQ4", "RQ5")
        },
    }

    @staticmethod
    def unavailable(name, arm):
        if arm in ("h10_nodoc", "h14_nodoc") and name in plan.CLINICAL:
            return "already without external documentation"
        return protocol.R1.unavailable(name, arm)

    @staticmethod
    def runtime():
        result = protocol.runtime()
        result["runner"].update(
            {
                "paper2.py": digest(Path(__file__)),
                "contrasts.csv": digest(SPEC / "contrasts.csv"),
                "matrix.csv": digest(SPEC / "matrix.csv"),
            }
        )
        return result

    @staticmethod
    def versions():
        versions = protocol.R1.versions()
        for arm, (native, component) in CONTROLS.items():
            versions[arm] = dict(
                sha256=plan.stamp(
                    [
                        arm + "@1",
                        component,
                        versions[native]["sha256"],
                        versions["h10"]["sha256"],
                        Paper2.reuse.get(arm),
                    ]
                )
            )
        return versions

    @staticmethod
    def verify(checkout=False, inventory_path=None):
        old = protocol.R1.verify(checkout=checkout, inventory_path=inventory_path)
        if Paper2.runtime()["runner"] != read(SPEC / "runner.json"):
            raise ValueError("Paper 2 implementation or protocol drift")
        rows = matrix(old)
        if plan.csv_text(rows) != (SPEC / "matrix.csv").read_text():
            raise ValueError("Paper 2 matrix drift")
        return rows

    @staticmethod
    def predict(question, arm, key, parent, context):
        if arm not in CONTROLS:
            return question.predict(arm, key, parent, context)
        noind = arm == "h14_noind"
        schema = question.s.noind if noind else question.s.nodoc
        masked = Question(schema, question.q, question.clock)
        if noind:
            # A full H.10 draft would already encode inferred descriptions.
            parent = schema.log.once(
                "stage",
                key + "/draft",
                context,
                lambda: masked.generate("h10", key + "_draft", None),
            )
            context = [*context, parent]
        return masked.predict(CONTROLS[arm][0], key, parent, context)

    @staticmethod
    def contrasts(log):
        rows = []
        cfg = log.config
        for name, positions in cfg["positions"].items():
            scope = "undocumented" if name in plan.CLINICAL else "documented"
            for pair in PAIRS:
                a, b = pair["intervention"], pair["control"]
                if pair["scope"] not in ("all", scope) or not {a, b} <= set(
                    cfg["arms"]
                ):
                    continue
                scores = [
                    [
                        log.get("score", protocol.case_key(name, i, arm))
                        for i in positions
                    ]
                    for arm in (a, b)
                ]
                row = dict(pair, dataset=name, **paired(*scores))
                if cfg.get("scope") == "full":
                    seen = set(cfg["development"][name])
                    for label, flag in (("development", True), ("other", False)):
                        row[label] = paired(
                            *[
                                [
                                    s
                                    for i, s in zip(positions, items, strict=True)
                                    if (i in seen) == flag
                                ]
                                for items in scores
                            ]
                        )
                rows.append(row)
        return rows


def paired(items, controls):
    metrics = evaluate.summary(items, controls)
    result = metrics["paired"]
    for label, n in (
        ("ex", metrics["answerable"]),
        ("refusal", len(items) - metrics["answerable"]),
    ):
        change = result[label]
        change.update(
            n=n, delta_pp=100 * (change["gains"] - change["losses"]) / n if n else None
        )
    return result


def matrix(old):
    versions = Paper2.versions()
    components = {
        r["id"]: r["componente"] for r in plan.read(plan.SPEC / "variants.csv")
    }
    components.update({a: text for a, (_, text) in CONTROLS.items()})
    rows = []
    for arm, rq in OWNER.items():
        native = CONTROLS[arm][0] if arm in CONTROLS else arm
        for item in old:
            if item["version"] != native + "@1":
                continue
            name = item["dataset"]
            unavailable = Paper2.unavailable(name, arm)
            condition = plan.condition(arm, name)
            rows.append(
                dict(
                    rq=rq,
                    role="core" if arm in CORE else "exploratory",
                    version=arm + "@1",
                    component=components[arm],
                    dataset=name,
                    n=item["n"],
                    control=native if arm in CONTROLS else item["control"],
                    reuse=Paper2.reuse.get(arm, ""),
                    status=unavailable
                    or (condition if condition.startswith("repetição") else "planned"),
                    definition=versions[arm]["sha256"],
                )
            )
    return rows


if __name__ == "__main__":
    os.umask(0o077)
    main(design=Paper2)
