"""Isolated synthetic interventions on copies only. No generation or clinical decisions."""

from contextlib import closing
from pathlib import Path
import sqlite3

from healthbench.database import connect
from healthbench.linking.profiler import quote

SCENARIOS = (
    "day1",
    "day30",
    "day365",
    "upper",
    "missing",
    "ties",
    "duplicate",
    "episode",
)
VITAL = "temperature sao2 heartrate respiration systemicsystolic systemicdiastolic systemicmean"
MIMIC_LABELS = dict(
    d_icd_diagnoses="long_title",
    d_icd_procedures="long_title",
    d_items="label",
    d_labitems="label",
    prescriptions="drug route",
    admissions="admission_type admission_location",
)
EICU_LABELS = dict(
    diagnosis="diagnosisname",
    treatment="treatmentname",
    lab="labname",
    medication="drugname routeadmin",
    patient="hospitaladmitsource",
    intakeoutput="celllabel",
)


def fields(db, table):
    return {
        c.lower(): (ty.lower(), bool(nn), bool(pk))
        for _, c, ty, nn, _, pk in db.execute(f"pragma table_info({quote(table)})")
    }


def observations(schema):
    if schema == "eicu":
        return (
            "vitalperiodic",
            "vitalperiodicid",
            "patientunitstayid",
            "observationtime",
        )
    return (
        "chartevents",
        "row_id",
        "stay_id" if schema == "mimic_iv" else "icustay_id",
        "charttime",
    )


def transformations(db, schema, scenario):
    if scenario.startswith("day"):
        days = int(scenario[3:])
        for (table,) in db.execute("select name from sqlite_schema where type='table'"):
            for col, (ty, _, _) in fields(db, table).items():
                if ty.startswith("timestamp"):
                    yield table, col, f"date({col},'-{days} days')||substr({col},11)"
    elif scenario == "upper":
        labels = EICU_LABELS if schema == "eicu" else MIMIC_LABELS
        for table, cols in labels.items():
            for col in cols.split():
                yield table, col, f"upper({col})"
    elif scenario == "missing":
        values = (
            {"vitalperiodic": VITAL}
            if schema == "eicu"
            else dict(
                chartevents="valuenum", labevents="valuenum", outputevents="value"
            )
        )
        for table, cols in values.items():
            for col in cols.split():
                definition = fields(db, table)
                if definition[col][1]:
                    raise ValueError("Not nullable")
                (pk,) = [k for k, v in definition.items() if v[2]]
                yield table, col, f"CASE WHEN {pk}%3=0 THEN NULL ELSE {col} END"
    else:
        table, pk, stay, clock = observations(schema)
        group = f"{stay},date({clock})" + (
            ",subject_id,hadm_id,itemid" if schema != "eicu" else ""
        )
        db.execute(
            f"CREATE TEMP TABLE first_time AS SELECT {pk}, min({clock}) over(partition by {group}) as t from {table}"
        )
        db.execute(f"CREATE UNIQUE INDEX temp.time_id ON first_time({pk})")
        yield table, clock, f"(select t from first_time f where f.{pk}={table}.{pk})"


def update(db, schema, scenario):
    specs = {}
    for t, c, expr in transformations(db, schema, scenario):
        specs.setdefault(t, {})[c] = expr
    counts = {}
    for t, mods in specs.items():
        table = quote(t)
        cols = fields(db, t)
        if not mods.keys() <= cols.keys() or any(cols[c][2] for c in mods):
            raise ValueError("Invalid modification")
        assigns = ",".join(f"{c}={expr}" for c, expr in mods.items())
        changed = " OR ".join(f"{c} IS NOT ({expr})" for c, expr in mods.items())
        expected = db.execute(
            f"SELECT count(*) FROM {table} WHERE {changed}"
        ).fetchone()[0]
        count = db.execute(f"UPDATE {table} SET {assigns} WHERE {changed}").rowcount
        if expected != count:
            raise ValueError("Change count mismatch")
        if scenario.startswith("day"):
            days = int(scenario[3:])
            bad = " OR ".join(
                f"""(s.{c} IS NULL)!=(d.{c} IS NULL) OR
             (s.{c} IS NOT NULL AND (julianday(s.{c})-julianday(d.{c}) IS NOT {days}
             OR substr(s.{c},11) IS NOT substr(d.{c},11)))"""
                for c in mods
            )
        else:
            bad = " OR ".join(f"s.{c} IS NOT d.{c}" for c in cols if c not in mods)
            if db.execute(f"SELECT 1 FROM {table} WHERE {changed} LIMIT 1").fetchone():
                raise ValueError("Postcondition failed")
        if db.execute(
            f"SELECT 1 FROM src.{table} s JOIN main.{table} d ON s.rowid=d.rowid WHERE {bad} LIMIT 1"
        ).fetchone():
            raise ValueError("Unexpected changes")
        counts[t.lower()] = count
    return counts


def insert(db, schema, scenario):
    table, pk, stay, clock = observations(schema)
    eicu = schema == "eicu"
    admissions, person, start = (
        ("patient", "uniquepid", "unitadmittime")
        if eicu
        else ("icustays", "subject_id", "intime")
    )
    cols = list(fields(db, table))
    top = db.execute(f"SELECT max({pk}) FROM {table}").fetchone()[0]
    expr = {c: f"e.{c}" for c in cols}
    expr[pk] = f"{top}+row_number() over(order by e.{pk})"
    if scenario == "duplicate":
        source = f"FROM {table} e WHERE e.{pk}%5=0"
    else:
        item = "" if eicu else ",itemid"
        db.execute(f"""CREATE TEMP TABLE next_stay AS
         SELECT {stay} as prev, {start} as prior_time,
         lead({stay}) over(partition by {person} order by {start},{stay}) as dest FROM {admissions}""")
        source = f"""FROM (SELECT *, row_number() over(partition by {stay}{item} order by {clock},{pk}) as rn FROM {table}) e
            JOIN next_stay n ON n.prev=e.{stay} JOIN {admissions} a ON a.{stay}=n.dest
            WHERE e.rn=1 AND a.{start}>n.prior_time AND a.{start}>e.{clock}"""
        expr[stay] = f"a.{stay}"
        expr[clock] = f"a.{start}"
        if not eicu:
            expr["hadm_id"] = "a.hadm_id"
            source += " AND a.subject_id=e.subject_id"
    if not eicu:
        source += f" AND EXISTS (SELECT 1 FROM icustays z WHERE z.{stay}=e.{stay} AND z.subject_id=e.subject_id AND z.hadm_id=e.hadm_id)"
    db.execute(
        f"CREATE TEMP TABLE added AS SELECT {','.join(f'{expr[c]} AS {c}' for c in cols)} {source}"
    )
    total = db.execute("select count(*) from added").fetchone()[0]
    n = db.execute(f"INSERT INTO {table} SELECT * FROM added ORDER BY {pk}").rowcount
    extra = "" if eicu else " AND a.subject_id=b.subject_id AND a.hadm_id=b.hadm_id"
    linked = db.execute(
        f"SELECT count(*) FROM added b JOIN {admissions} a ON a.{stay}=b.{stay}{extra}"
    ).fetchone()[0]
    if not eicu:
        if db.execute(
            "SELECT 1 FROM added b LEFT JOIN d_items i ON b.itemid=i.itemid WHERE i.itemid IS NULL LIMIT 1"
        ).fetchone():
            raise ValueError("Unlinked item")
    if (
        n != total
        or linked != n
        or db.execute(
            f"SELECT * FROM added EXCEPT SELECT * FROM {table} WHERE {pk}>{top}"
        ).fetchone()
    ):
        raise ValueError("Unlinked or unexpected insertion")
    return {table: n}


def build(original: Path, target: Path, schema, scenario):
    if (
        target.exists()
        or scenario not in SCENARIOS
        or schema not in {"mimic_iv", "mimic_iii", "eicu"}
    ):
        raise ValueError("Expected a fresh target and planned intervention")
    with (
        closing(connect(original)) as src,
        closing(sqlite3.connect(target, uri=True)) as db,
    ):
        src.backup(db)
        db.execute("PRAGMA foreign_keys=OFF")
        db.execute(
            "ATTACH DATABASE ? AS src", (original.resolve().as_uri() + "?mode=ro",)
        )
        if db.execute(
            "select 1 from main.sqlite_schema where type='trigger'"
        ).fetchone():
            raise ValueError("Unexpected triggers")
        adding = scenario in {"duplicate", "episode"}
        with db:
            counts = (insert if adding else update)(db, schema, scenario)
        if not sum(counts.values()) or db.execute(
            "PRAGMA main.integrity_check"
        ).fetchall() != [("ok",)]:
            raise ValueError("Empty intervention or corrupt copy")
        for (t,) in src.execute("SELECT name FROM sqlite_schema WHERE type='table'"):
            a = src.execute(f"select count(*) from {quote(t)}").fetchone()[0]
            b = db.execute(f"select count(*) from main.{quote(t)}").fetchone()[0]
            if b - a != (counts.get(t.lower(), 0) if adding else 0):
                raise ValueError("Unexpected cardinality")
        return counts
