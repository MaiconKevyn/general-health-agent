"""Retrospective B.1 diagnostics only. Never import these probes into generation."""

import re

import sqlglot
from sqlglot import exp

# Avoid interpreting = and quotes inside strings, comments or identifiers.
TOKEN = re.compile(
    r"""'(?:''|[^'])*'|"(?:""|[^"])*"|\[[^\]]*\]|\x60[^\x60]*\x60|--[^\n]*|/\*.*?\*/|(?<![!<>=])=\s*(?P<literal>'(?:''|[^'])*')""",
    re.S,
)


def nocase(sql, field=None):
    """Add SQLite's ASCII case folding to literal equalities in the saved SQL."""
    if "collate" in sql.lower():
        return sql

    def replace(m):
        if not m["literal"] or not re.search("[a-zA-Z]", m["literal"]):
            return m[0]
        if field and not re.search(
            r"\b" + re.escape(field) + r"\s*$", sql[: m.start()], re.I
        ):
            return m[0]
        return m[0] + " COLLATE NOCASE"

    return TOKEN.sub(replace, sql)


def project(rows, position=0):
    result = []
    for row in rows:
        v = row[position] if position < len(row) else row[0]
        if isinstance(v, str):
            v = {"yes": 1, "no": 0, "true": 1, "false": 0}.get(v.strip().lower(), v)
        result.append((v,))
    return result


def measure(sql):
    """Choose the sole aggregate, falling back to column one."""
    q = sqlglot.parse_one(sql, read="sqlite")
    if not isinstance(q, exp.Select) or any(x.is_star for x in q.expressions):
        return 0
    indices = [
        i
        for i, x in enumerate(q.expressions)
        if x.find(exp.Avg, exp.Sum, exp.Min, exp.Max)
    ]
    return indices[0] if len(indices) == 1 else 0


def ranked(sql):
    """Compare the same serialization with and without top-N ties."""
    if not re.search(r"\bCOUNT\s*\(", sql, re.I):
        return None
    q = sqlglot.parse_one(sql, read="sqlite")
    if (
        not isinstance(q, exp.Select)
        or not q.args.get("order")
        or not q.args.get("limit")
        or q.args.get("offset")
    ):
        return None
    n = q.args["limit"].expression.sql()
    order = q.args["order"].expressions[0]
    if not n.isdigit() or not 2 <= int(n) <= 10 or not order.args.get("desc"):
        return None
    value = order.this
    if isinstance(value, exp.Column) and not value.table:
        value = next(
            (
                e.this
                for e in q.expressions
                if e.alias and e.alias.lower() == value.name.lower()
            ),
            value,
        )
    if isinstance(value, exp.Literal):
        return None
    control = q.sql(dialect="sqlite")
    q.set("order", None)
    q.set("limit", None)
    q = q.select(
        f"DENSE_RANK() OVER (ORDER BY {value.sql(dialect='sqlite')} DESC) AS __probe",
        dialect="sqlite",
    )
    return control, f"SELECT * FROM ({q.sql(dialect='sqlite')}) WHERE __probe <= {n}"


def spider_variants(sql):
    return {
        "inner": re.sub(r"\bleft\s+(outer\s+)?join\b", "JOIN", sql, flags=re.I),
        "cast": re.sub(
            r'\bcast\(\s*([\w".\x60]+)\s+as\s+(integer|real|float|numeric)\s*\)',
            r"\1",
            sql,
            flags=re.I,
        ),
        "remove_distinct": re.sub(
            r"\bSELECT\s+DISTINCT\s+", "SELECT ", sql, flags=re.I
        ),
        "count_all": re.sub(r"\bCOUNT\(\s*DISTINCT\s+", "COUNT(", sql, flags=re.I),
        "limit_one": sql.strip().rstrip(";") + " LIMIT 1"
        if re.search(r"\b(max|min|rank|dense_rank)\s*\(", sql, re.I)
        and not re.search(r"\blimit\b", sql, re.I)
        else sql,
    }


def ref_variants(case):
    # Reference sensitivity only. Never count these changes as model improvements.
    sql = case.gold
    tests = {
        "reference_case": re.sub(
            r"""(?<![!<>=])=\s*('(?:''|[^'])*'|"[^"]*")""",
            lambda m: m[0] + " COLLATE NOCASE" if re.search("[a-zA-Z]", m[1]) else m[0],
            sql,
        )
    }
    if case.db.stem == "flight_2":
        tests["reference_spaces"] = (
            """WITH flights AS
        (SELECT Airline, FlightNo, trim(SourceAirport) AS SourceAirport,
        trim(DestAirport) AS DestAirport FROM main.flights),
        airports AS (SELECT trim(City) AS City, AirportCode, AirportName,
        Country, CountryAbbrev FROM main.airports) """
            + sql
        )
    return tests


def sentinels(sql):
    marker = """superhero AS (SELECT id,superhero_name,NULLIF(full_name,'-') AS full_name,
    gender_id,eye_colour_id,hair_colour_id,skin_colour_id,race_id,publisher_id,
    alignment_id,NULLIF(height_cm,0) AS height_cm,NULLIF(weight_kg,0) AS weight_kg
    FROM main.superhero)"""
    if re.match(r"^\s*WITH\s+", sql, re.I):
        return re.sub(r"^\s*WITH\s+", "WITH " + marker + ", ", sql, flags=re.I)
    return "WITH " + marker + " " + sql


def timeout_probe(sql):
    """Only for the reviewed positive subqueries of the frozen B.1 run."""
    if re.search(r"\bNOT\s+EXISTS\b", sql, re.I):
        return sql
    sql = sql.replace(
        "(SELECT COUNT(*) FROM comments AS c2 WHERE c2.PostId = c.PostId) = 1",
        "c.PostId IN (SELECT PostId FROM comments GROUP BY PostId HAVING COUNT(*) = 1)",
    )
    return re.sub(
        r"\bEXISTS\s*\(\s*SELECT\s+1\s+FROM\s+([^()]+?)\s+WHERE\s+(\w+\.\w+)\s*=\s*(\w+\.\w+)\s*(AND\s+)?",
        lambda m: f"{m[3]} IN (SELECT {m[2]} FROM {m[1]}" + (" WHERE " if m[4] else ""),
        sql,
        flags=re.I,
    )
