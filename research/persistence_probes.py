"""Retrospective, read-only diagnostic probes. Never used in generation or scoring."""

import re
from sqlglot import exp, parse_one
from .robust_run import fingerprint


def same(a, b):
    return fingerprint(a) == fingerprint(b)


def without_nulls(sql):
    # Filter both the timestamp selector and the scalar measurement.
    q, n = re.subn(
        r"(?i)\bfrom (chartevents|labevents) where ",
        r"FROM \1 WHERE \1.valuenum IS NOT NULL AND ",
        sql,
    )
    if n not in (1, 4):
        raise ValueError("Unexpected measurement selector")
    return q


def ranked_rows(sql, *, keep_clock=False):
    """Replace the distinct-clock lookup with record rank at the same offset."""
    root = parse_one(sql, read="sqlite")
    edits = 0
    for stmt in list(root.find_all(exp.Select)):
        cond = stmt.args.get("where")
        if cond is None or not isinstance(cond.this, exp.And):
            continue
        eq = cond.this.expression
        if not isinstance(eq, exp.EQ) or not isinstance(eq.expression, exp.Subquery):
            continue
        sub = eq.expression.this
        if not sub.args.get("distinct") or not sub.args.get("order"):
            continue
        order = sub.args["order"].copy()
        clock = order.expressions[0]
        table = clock.this.table
        if table not in ("chartevents", "labevents", "vitalperiodic"):
            raise ValueError("Unexpected event table")
        key = "row_id" if table != "vitalperiodic" else "vitalperiodicid"
        order.append(
            "expressions",
            exp.Ordered(
                this=exp.column(key, table=table),
                desc=clock.args.get("desc"),
                nulls_first=clock.args.get("nulls_first"),
            ),
        )
        if keep_clock:
            stmt.set("order", order)
            stmt.limit(1, copy=False)
            edits += 1
            continue
        cond.set("this", cond.this.this.copy())
        stmt.set("order", order)
        for name in ("limit", "offset"):
            if sub.args.get(name):
                stmt.set(name, sub.args[name].copy())
        edits += 1
    if edits != 2:
        raise ValueError("Expected two scalar measurements")
    return root.sql(dialect="sqlite")


def without_defaults(sql):
    tree = parse_one(sql, read="sqlite")
    edits = 0
    for fn in list(tree.find_all(exp.Coalesce)):
        if len(fn.expressions) == 1 and fn.expressions[0].sql() in ("0", "0.0"):
            fn.replace(fn.this.copy())
            edits += 1
    if not edits:
        raise ValueError("Missing zero fallback")
    return tree.sql(dialect="sqlite")


def replace(sql, pattern, repl, n=1):
    changed, count = re.subn(pattern, repl, sql, flags=re.I)
    if count != n:
        raise ValueError("Unexpected probe site count")
    return changed


def reversed_sequence(sql):
    return replace(
        sql,
        "t1.diagnosistime < t2.diagnosistime",
        "t1.diagnosistime > t2.diagnosistime",
    )


def inspect_pair(group, scenario, queries, values, run):
    ref, *agents = values
    g, *pred = queries

    def against_agents(label, query):
        rows = run(query)
        return label, sum(same(rows, a) for a in agents)

    if scenario == "missing" and group in {"position", "extreme"}:
        filtered = run(without_nulls(g))
        if group == "extreme":
            chosen = run(
                replace(g, r"^select (\w+)\.charttime ", r"select \1.valuenum ")
            )
            if chosen != [(None,)]:
                raise ValueError("Expected a null-valued reference row")
            if not filtered:
                return "no_numeric_extreme", sum(
                    not a or a == [(None,)] for a in agents
                )
        count = sum(same(filtered, a) for a in agents)
        if group == "position" and not count:
            rank = run(ranked_rows(g))
            together = run(ranked_rows(without_nulls(g)))
            if not all(same(together, a) for a in agents):
                raise ValueError("Unresolved position")
            return (
                "rank_alone" if all(same(rank, a) for a in agents) else "rank_and_null"
            ), 3
        return "exclude_null", count
    if group == "position":
        return against_agents("rank_records", ranked_rows(g))
    if group in {"multiplicity", "tied_value"}:
        unique = set(ref)
        if not all(len(a) == 1 and set(a) <= unique for a in agents):
            raise ValueError("Result not drawn from tied rows")
        if len(unique) == 1:
            return against_agents(
                "distinct", f"SELECT DISTINCT * FROM ({g.rstrip(' ;')})"
            )
        return "one_of_many", 3
    if group == "zero":
        return "remove_zero", sum(same(run(without_defaults(q)), ref) for q in pred)
    if group == "comparison":
        root = parse_one(g, read="sqlite")
        operands = [root.expressions[0].this, root.expressions[0].expression]
        if len(operands) != 2 or all(
            run(x.this.sql(dialect="sqlite")) for x in operands
        ):
            raise ValueError("Expected a missing operand")
        return "absent_operand", sum(a == [(0,)] for a in agents)
    if group == "projection":
        return against_agents(
            "test_column", replace(g, r"\bspec_type_desc\b", "test_name")
        )
    if group == "unit":
        q = replace(
            g, r"distinct diagnosis.patientunitstayid", "distinct patient.uniquepid"
        )
        q = replace(
            q,
            "from diagnosis where",
            "from diagnosis join patient using(patientunitstayid) where",
        )
        if not same(run(q), ref):
            raise ValueError("Identity also changed the observed result")
        exact = re.search(r"(?i)diagnosisname = ('[^']+')", g)[1]
        return "term_not_unit", sum(
            same(run(replace(x, r"like '[^']+'", "= " + exact)), ref) for x in pred
        )
    if group == "sequence":
        return against_agents("reverse_order", reversed_sequence(g))
    if group == "episode":
        q = replace(
            g,
            r"select patient.uniquepid,",
            "select patient.patientunitstayid, patient.uniquepid,",
            2,
        )
        q = replace(
            q,
            r"where t1.treatmenttime <",
            "where t1.patientunitstayid = t2.patientunitstayid and t1.treatmenttime <",
        )
        return against_agents("same_stay", q)
    if group == "event_date":
        return "date_of_diagnosis", sum(
            same(run(replace(q, r"p\.hospitaladmittime", "d.diagnosistime", 2)), ref)
            for q in pred
        )
    if group == "broad":
        literal = re.search(r"(?i)d_items.label = ('[^']+')", g)[1]
        return "exact_label", sum(
            same(run(replace(q, r"like\s+'[^']+'", "= " + literal)), ref) for q in pred
        )
    if group == "admission":
        term = re.search(r"(?i)admission_location = ('[^']+')", g)[1]
        return "arrival_source", sum(
            same(
                run(
                    replace(
                        q,
                        r"(?:lower\()?admission_type\)?\s*=\s*'[^']*'",
                        "admission_location = " + term,
                    )
                ),
                ref,
            )
            for q in pred
        )
    if group == "pairing":
        q = replace(
            g,
            "select admissions.subject_id,",
            "select admissions.hadm_id, admissions.subject_id,",
            2,
        )
        q = replace(
            q,
            "where t1.charttime <",
            "where t1.hadm_id = t2.hadm_id and t1.charttime <",
        )
        return against_agents("same_admission", q)
    if group == "calendar":
        q = replace(
            g,
            r"datetime\(([\w.]+),'start of year'\) = datetime\(('[^']+'),'start of year','-1 year'\)",
            r"datetime(\1) <= datetime(\2,'-1 year')",
        )
        return against_agents("through_cutoff", q)
    if group == "simultaneous":

        def equal_starts(sql, require_month):
            tree = parse_one(sql, read="sqlite")
            joins = [
                stmt for stmt in tree.find_all(exp.Select) if stmt.args.get("joins")
            ]
            if len(joins) != 1:
                raise ValueError("Unexpected overlap query")
            stmt = joins[0]
            a, b = (
                stmt.args["from_"].this.alias_or_name,
                stmt.args["joins"][0].this.alias_or_name,
            )
            stmt.where(f"{a}.startdate = {b}.startdate", copy=False)
            if require_month:
                start = re.search(r"'[0-9]{4}-[0-9]{2}-01 00:00:00'", sql)[0]
                stmt.where(f"{a}.startdate >= {start}", copy=False)
            return run(tree.sql(dialect="sqlite"))

        if not all(
            same(equal_starts(q, False), a) for q, a in zip(pred, agents, strict=True)
        ):
            raise ValueError("Onset equality affected the result")
        return "month_entry", sum(equal_starts(q, True) == [(None,)] for q in pred)
    if group == "names":
        if len(ref) > 1:
            if not all(len(a) == 1 and set(a) < set(ref) for a in agents):
                raise ValueError("Expected a partial set of labels")
            return "agent_subset", 3
        if not (
            set(ref) < set(agents[0]) == set(agents[1])
            and set(agents[2]) < set(agents[0])
            and ref != agents[2]
        ):
            raise ValueError("Expected divergent tie handling")
        return "mixed_subset", None
    if group == "relative":
        cutoff = re.search(r"(?i)datetime\('[^']+', ?'-2 months'\)", pred[0])[0]
        q = replace(
            g,
            r"where t1.charttime < t2.charttime .*? group by",
            "where T1.charttime >= " + cutoff + " group by",
        )
        return against_agents("clock_window", q)
    raise ValueError("Unknown group")
