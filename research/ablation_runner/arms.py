"""R1 dispatch. No reference, scoring outcome or case identifier enters a prompt."""

from functools import cached_property
import json
import sqlite3

from healthbench import (
    agent,
    combined,
    conditional,
    d1_variants,
    database,
    dictionaries,
    g1,
    grounding,
    h9,
    h10,
    h11,
    h12,
    h13,
    h14,
    h15,
    h16,
    h17,
    h18,
    h19,
    inference,
    output,
    planning,
    projection,
    ranking,
    temporal,
)
from healthbench.linking import coverage, semantics
from research import ablation_plan as plan, g1_repair, sihrd9_score
from .store import fingerprint

BASES = dict(
    a=agent, b=agent, b1=output, b2=planning, c1=projection, c2=ranking, c3=combined
)
REVIEWS = dict(h11=h11, h12=h12, h13=h13, h14=h14, h15=h15, h18=h18, h19=h19)


def dependencies(arm, reuse=plan.REUSE):
    stage = reuse.get(arm)
    if stage:
        parent = stage.split(".")[0]
        yield from dependencies(parent, reuse)
        yield parent


def compiler(client, model, s, job, initial):
    prompt = agent.messages(**job)
    prompt[0]["content"] = (prompt[0]["content"] + combined.INSTRUCTIONS).replace(
        "SQLite", s.dialect
    )

    def check(sql):
        if s.duck is not None:
            return g1_repair.check(s.duck, sql)
        return g1.check_sqlite(s.path, sql)

    def revise(messages):
        result = client.chat.completions.create(
            model=model, messages=messages, response_format=agent.FORMAT, store=False
        )
        c = result.choices[0]
        try:
            data = json.loads(c.message.content or "")
            if (
                c.finish_reason == "stop"
                and isinstance(data, dict)
                and set(data) == {"sql"}
            ):
                sql = data["sql"]
                if sql is None or isinstance(sql, str) and sql.strip():
                    return data
        except (TypeError, ValueError):
            pass
        return {"invalid": True}

    return g1.review(s.mirror, initial, prompt, check, revise)


def inspect_join(s, sql):
    if s.duck is not None:
        import duckdb

        def run(query, timeout):
            return sihrd9_score.execute(s.duck, query, timeout, series=True)

        errors = (duckdb.Error, RuntimeError)
    else:

        def run(query, timeout):
            return database.execute(s.path, query, timeout)

        errors = (sqlite3.Error,)
    return coverage.inspect(
        sql, s.ddl, run, dialect=s.dialect, public=s.public, errors=errors
    )


class Question:
    def __init__(self, schema, question, clock):
        self.s = schema
        self.q = question
        self.clock = clock
        self.duck = schema.duck is not None
        self.basic = dict(ddl=schema.ddl, question=question, dialect=schema.dialect)

    @cached_property
    def job(self):
        return dict(
            ddl=self.s.ddl,
            question=self.q,
            reference_time=self.clock,
            evidence=self.s.builder.build(self.q),
        )

    @cached_property
    def analytic(self):
        evidence = self.s.discovery.evidence(
            "e1", self.q, self.job["evidence"] if self.duck else None
        )
        if self.duck:
            evidence = semantics.evidence("f6", self.q, evidence, {}, self.s.external)
        return dict(self.basic, reference_time=self.clock, evidence=evidence)

    @cached_property
    def semantic(self):
        return dict(self.job, entries=self.s.catalog[2].lookup(self.q))

    def generate(self, arm, key, parent):
        s = self.s
        transport = s.transport
        client = transport.client(key, self.duck)
        model = transport.model

        def step(name, data, fn):
            return s.log.once(
                "stage", key + "/" + name, [s.log.identity, s.identity, data], fn
            )

        if arm == "a":
            return agent.predict(client, model, s.ddl, self.q, self.clock)
        if arm in BASES:
            return BASES[arm].predict(client, model, **self.job)
        if parent and parent.get("invalid"):
            return dict(sql=None, invalid=True, decision="invalid_parent")
        if arm == "d1":
            return {"sql": parent["sql"]}
        if arm == "g1":
            return compiler(client, model, s, self.job, parent)
        if arm.startswith("e"):
            evidence = s.discovery.evidence(arm, self.q, self.job["evidence"])
            result = combined.predict(
                client, model, **dict(self.job, evidence=evidence)
            )
            if arm in ("e3", "e5"):
                result["matches"] = len(
                    evidence["lookup_candidates_field_value_similarity"]
                )
            return result
        if arm.startswith("f"):
            base = s.discovery.evidence(
                "e1",
                self.q,
                self.job["evidence"] if self.duck or arm in ("f1", "f2") else None,
            )
            if arm in ("f1", "f2"):
                base = base | s.extra[arm]
            if arm in ("f4", "f5", "f6"):
                base = semantics.evidence(
                    arm,
                    self.q,
                    base,
                    {} if arm == "f6" else s.blocks,
                    s.external if arm == "f6" else None,
                )
            return inference.predict(
                client,
                model,
                **self.basic,
                reference_time=self.clock,
                evidence=base,
                variant=arm if arm in ("f1", "f2") else "f3",
            )
        if arm in ("h1", "h2"):
            return (temporal if arm == "h1" else conditional).predict(
                client, model, **self.analytic
            )
        if arm == "h3":
            sql = grounding.validate_sql(s.mirror, parent["sql"])[0]
            report = step("coverage", sql, lambda: inspect_join(s, sql))
            if not coverage.feedback(report):
                return dict(sql=parent["sql"], decision="skipped")
            return coverage.revise(client, model, self.analytic, parent, report)
        if arm in d1_variants.ARMS:
            job = dict(self.job, dialect=s.dialect, arm=arm)
            if arm == "h4":
                job["evidence"] = dict(job["evidence"] or {}, profile=s.profile)
            return d1_variants.predict(client, model, **job)
        if arm in dictionaries.ARMS:
            doc = s.external if arm == "h7" else s.inferred
            return dictionaries.predict(
                client,
                model,
                **self.job,
                arm=arm,
                definitions=doc.lookup(self.q) if doc else {},
            )
        if arm == "h9":
            proposal = h9.plan(client, model, **self.basic)
            checks = step(
                "probes", proposal["tests"], lambda: s.probe(proposal["tests"])
            )
            return h9.predict(client, model, **self.job, facts=checks["facts"])
        if arm == "h10":
            return h10.predict(client, model, **self.semantic)
        if arm in ("h16", "h17"):
            module = h16 if arm == "h16" else h17
            job = module.prepare_job(
                dict(self.semantic, dialect=s.dialect), s.cardinality
            )
            draft = module.predict(client, model, **job)
            if draft.get("invalid"):
                return draft
            review = module.review_job(job, draft, s.catalog[1], s.graph)
            return dict(h14.predict(client, model, **review), initial=draft["sql"])
        draft = parent["sql"]
        if arm == "h18":

            def reader(query, timeout):
                return sihrd9_score.execute(s.duck, query, timeout=timeout, series=True)

            def prepare():
                return h18.prepare_job(
                    **self.basic,
                    draft=draft,
                    execute=reader if self.duck else h18.sqlite_reader(s.path),
                )

            job = step("multiplicity", draft, prepare)
        elif arm == "h19":
            job = h19.prepare_job(
                **self.basic,
                draft=draft,
                entries=self.semantic["entries"],
                columns=s.mirror_names,
            )
        else:
            job = dict(self.semantic, dialect=s.dialect, draft=draft)
            if arm == "h13":
                job = h13.prepare_job(job, s.catalog[1])
            if arm in ("h14", "h15"):
                job = REVIEWS[arm].prepare_job(job, s.catalog[1], s.graph)
        return REVIEWS[arm].predict(client, model, **job)

    def predict(self, arm, key, parent, context):
        def run():
            raw = self.generate(arm, key, parent)
            if "sql" not in raw and not raw.get("invalid"):
                raise ValueError("Missing prediction")
            final = (
                raw
                if arm in BASES or arm == "g1"
                else grounding.apply(self.s.mirror, raw)
            )
            return dict(
                raw=raw,
                final=dict(
                    sql=final.get("sql"),
                    invalid=bool(final.get("invalid")),
                    grounding=final.get("grounding"),
                ),
                parent=fingerprint(parent) if parent else None,
            )

        return self.s.log.once("prediction", key, context, run)
