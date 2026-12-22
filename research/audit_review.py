"""A new, disjoint cohort using the unchanged CR-1 instrument. Local use only."""

import argparse
from collections import defaultdict
import os
import re
from pathlib import Path
from zipfile import ZipFile

from . import clinical_review as cr, clinical_agreement as ca
from .audit_tables import (
    DBS,
    ROBUST,
    RUNS,
    SCENARIOS,
    STUDY,
    HIT,
    groups,
    group_cases,
    original_pairs,
    verify_inputs,
    rows,
    csv_bytes,
    sha,
)

CHANGES = {
    **{f"day{n}": f"Recuar todos os horários em {n} dia(s)." for n in (1, 30, 365)},
    "missing": "Remover medições anuláveis nas linhas com chave divisível por três.",
    "ties": "Empatar horários de observações no primeiro do dia por internação e item.",
    "duplicate": "Duplicar observações com chave divisível por cinco.",
    "episode": "Copiar a primeira observação de cada item para o início da próxima internação em UTI da mesma pessoa.",
}


def selection():
    verify_inputs()
    excluded = cr.sample()
    cases, pairs = group_cases((ROBUST / "pairs.csv").read_bytes())
    strict = dict(original_pairs())
    panels = dict(groups((RUNS / "outcomes.csv").read_bytes()))
    strata = defaultdict(list)
    for code, row in cases.items():
        db, i = row["dataset"], row["ordinal"]
        if code in excluded or not row["eligible"]:
            continue
        q = panels[db][int(i) - 1]
        repeated = all(r["d1"] == HIT for r in q)
        diff = strict[db, i]
        if not diff and not all(r["state"] == "same" for r in pairs[code].values()):
            continue
        strata[db, repeated, bool(diff)].append(code)
    selected = {}
    for db in DBS:
        for repeated, size in ((True, 10), (False, 5)):
            layer = db + ("_repeated" if repeated else "_later")

            def take(diff, db=db, repeated=repeated, size=size):
                pool = sorted(
                    strata[db, repeated, diff], key=lambda k: sha(("cr2|" + k).encode())
                )
                if len(pool) < size:
                    raise ValueError("Not enough cases")
                return pool[:size]

            for a, b in zip(take(True), take(False), strict=True):
                scene = next(
                    s for s in SCENARIOS if s in strict[db, cases[a]["ordinal"]]
                )
                selected[a] = (cases[a], layer + "_divergence", scene)
                selected[b] = (cases[b], layer + "_control", scene)
    return selected


def display_pair(question, gold, candidate):
    """Preserve keyword case on both sides if capitalization changes a parse."""
    import sqlglot
    import sqlparse

    queries = (gold, candidate)
    ids = set(re.findall(r"\bpatient\s+(\d[\d-]*)\b", question, re.I))
    if len(ids) > 1:
        raise ValueError("Unexpected patient count")
    for options in (dict(keyword_case="upper", strip_whitespace=True), {}):
        formatted = [
            sqlparse.format(
                sql.strip().rstrip(";"), strip_comments=True, reindent=True, **options
            )
            for sql in queries
        ]
        if all(
            sqlglot.parse(a, read="sqlite") == sqlglot.parse(b, read="sqlite")
            for a, b in zip(queries, formatted, strict=True)
        ):
            break
    else:
        raise ValueError("SQL changed in formatting")
    for value in ids:
        pattern = r"\b" + re.escape(value) + r"\b"
        if not all(re.search(pattern, s) for s in formatted):
            raise ValueError("Patient token not aligned")
        question = re.sub(pattern, "P1", question)
        formatted = [re.sub(pattern, "P1", sql) for sql in formatted]
    if any(re.search(r"\b\d{5,}\b", s) for s in [question, *formatted]):
        raise ValueError("Inspect possible unmasked identifier")
    return question, formatted


def receipt(selected, folder):
    return dict(
        key=cr.sha(folder / "PRIVATE-key.json"),
        protocol=cr.sha(STUDY / "clinical.md"),
        selection=sha(
            str(sorted((k, g, s) for k, (_, g, s) in selected.items())).encode()
        ),
    )


def source(selected):
    from .semantic import check, read_inputs

    check("preflight.sha256")
    lookup = {
        (r["dataset"], r["ordinal"]): code for code, (r, _, _) in selected.items()
    }
    cases, catalogs = {}, {}
    for c, i, status, _, pred, post, _, _ in read_inputs():
        code = lookup.get((c.db.stem, str(i)))
        if code is None:
            continue
        if status != HIT or code in cases:
            raise ValueError("Unexpected original")
        if c.db not in catalogs:
            catalogs[c.db] = cr.catalog(c.db)
        q, pair = display_pair(c.question, post(c.gold), post(pred["sql"]))
        cases[code] = dict(
            group=selected[code][1],
            question=q,
            clock=c.reference_time,
            pair=pair,
            schema=catalogs[c.db],
        )
    if cases.keys() != selected.keys():
        raise ValueError("Incomplete cohort")
    return cases


def prepare(out):
    selected = selection()
    key = cr.issue(out, source(selected), ["R1", "R2"])
    later = cr.private_dir(out / "PRIVATE-after-votes")
    for role, entry in key["files"].items():
        mapping = key["packets"][entry["packet"]]
        data = [
            dict(
                codigo=k,
                cenario=CHANGES[selected[v["case"]][2]],
                plausibilidade="",
                motivo="",
            )
            for k, v in mapping.items()
        ]
        (later / f"{role}.csv").write_bytes(csv_bytes(data))
    cr.dump(out / "PRIVATE-cr2.json", receipt(selected, out))


def verify(folder):
    """Cross-check the two private packages and delayed sheets, without revealing cases."""
    selected = selection()
    meta = ca.read(folder / "PRIVATE-cr2.json")
    if meta != receipt(selected, folder):
        raise ValueError("Cohort or key changed")
    key = ca.read(folder / "PRIVATE-key.json")
    if set(key["files"]) != {"R1", "R2"}:
        raise ValueError("Expected two readers")
    sides = {}
    for role, entry in key["files"].items():
        archive = folder / f"{role}.zip"
        if (
            cr.sha(archive) != entry["zip"]
            or cr.sha(folder / f"{role}.html") != entry["sha256"]
        ):
            raise ValueError("Changed review package")
        with ZipFile(archive) as z:
            if (
                set(z.namelist()) != {"avaliacao.html", "treino.html", "instrucoes.txt"}
                or sha(z.read("avaliacao.html")) != entry["sha256"]
                or z.testzip()
            ):
                raise ValueError("Unexpected package contents")
        mapping = key["packets"][entry["packet"]]
        sheet = rows((folder / "PRIVATE-after-votes" / f"{role}.csv").read_bytes())
        if (
            len(sheet) != len(selected)
            or {r["codigo"] for r in sheet} != mapping.keys()
        ):
            raise ValueError("Delayed sheet does not match assigned packet")
        sides[role] = {}
        for row in sheet:
            info = mapping[row["codigo"]]
            code = info["case"]
            _, group, scene = selected[code]
            if (
                row["cenario"] != CHANGES[scene]
                or info["group"] != group
                or row["plausibilidade"]
                or row["motivo"]
            ):
                raise ValueError("Unexpected scenario or filled template")
            sides[role][code] = info["reference"]
        if (
            sides[role].keys() != selected.keys()
            or abs(list(sides[role].values()).count("A") * 2 - len(selected)) > 1
        ):
            raise ValueError("Unbalanced allocation")
    if any({sides["R1"][k], sides["R2"][k]} != {"A", "B"} for k in selected):
        raise ValueError("Expected opposite orientations")
    return selected, meta


def compare(folder, r1, r2, out):
    selected, meta = verify(folder)
    reviews = ca.load_answers(folder, {"R1": r1, "R2": r2})
    report = ca.compare(reviews["R1"], reviews["R2"])
    if reviews["R1"].keys() != selected.keys() or any(
        r["group"] != selected[k][1] for k, r in reviews["R1"].items()
    ):
        raise ValueError("Unexpected CR-2 cases")
    out = cr.private_dir(out)
    report["inputs"] = dict(R1=cr.sha(r1), R2=cr.sha(r2), **meta)
    cr.dump(out / "PRIVATE-agreement.json", report)
    cr.dump(out / "PRIVATE-reviews.json", reviews)
    if report["pending"]:
        cr.issue(
            out / "third", source({k: selected[k] for k in report["pending"]}), ["R3"]
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True)
    for action, handler, options in [
        ("prepare", prepare, ("out",)),
        ("verify", verify, ("folder",)),
        ("compare", compare, ("folder", "r1", "r2", "out")),
        ("close", ca.close, ("analysis", "r3", "out")),
    ]:
        sub = actions.add_parser(action)
        for option in options:
            sub.add_argument("--" + option, type=Path, required=option != "r3")
        sub.set_defaults(handler=handler)
    args = vars(parser.parse_args())
    os.umask(0o077)
    args.pop("handler")(**args)
