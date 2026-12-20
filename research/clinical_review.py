"""Build offline, blinded SQL review forms. Never import this from the agent."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import secrets
from zipfile import ZIP_DEFLATED, ZipFile

from .semantic_tables import STUDY, rows, verify
from .tables import ROOT

VERSION = "CR-1"
FOLDER = ROOT / "experiments/2026-12-20-clinical-review"
MANIFEST = "dfc533c2c67c063aa5efe2d919ba08bf8706793d07396f80ff91d02801c27437"
TEMPLATE = Path(__file__).with_name("clinical_form.html")
RNG = secrets.SystemRandom()
TEXT = ("intent", "reason")
OPTIONS = {
    "clarity": {
        "clear": "Clara",
        "ambiguous": "Mais de uma leitura",
        "insufficient": "Falta contexto",
    },
    "adequacy": {"yes": "Adequada", "no": "Inadequada", "unknown": "Indeterminada"},
    "effect": {
        "same": "Sem diferença relevante",
        "different": "Pode mudar a resposta",
        "unknown": "Incerto",
    },
    "axis": {
        "none": "Nenhuma",
        "source": "Fonte ou tipo de evento",
        "value": "Valor ou filtro",
        "window": "Período ou limite temporal",
        "visit": "Visita ou evento de referência",
        "order": "Ordem ou empate",
        "missing": "Dado ausente ou negativa",
        "aggregation": "Agregação ou projeção",
        "other": "Outro",
        "unknown": "Indeterminado",
    },
    "confidence": {"high": "Alta", "medium": "Média", "low": "Baixa"},
    "exposure": {"no": "Não", "yes": "Sim ou possível"},
}
FIELDS = ("clarity", "A", "B", "effect", "axis", "confidence", "exposure")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sample():
    if sha(STUDY / "manifest.json") != MANIFEST:
        raise ValueError("Unexpected source study")
    verify()
    strata = {}
    for row in rows((STUDY / "cases.csv").read_bytes()):
        groups = set(row["strata"].split()) & {"fn", "fp", "gain"}
        if row["test"] == "witness":
            groups.add("counterexample")
        if not groups:
            continue
        if len(groups) != 1 or row["case"] in strata:
            raise ValueError("Overlapping selection")
        strata[row["case"]] = (row, groups.pop())
    if Counter(g for _, g in strata.values()) != {
        "fn": 32,
        "fp": 8,
        "gain": 15,
        "counterexample": 11,
    }:
        raise ValueError("Unexpected cohort")
    return strata


def display_pair(question, gold, prediction):
    """Apply identical SQL presentation to both sides, with a parse-tree guard."""
    import sqlparse
    import sqlglot

    ids = set(re.findall(r"\bpatient\s+(\d[\d-]*)\b", question, re.I))
    if len(ids) > 1:
        raise ValueError("Unexpected patient count")
    formatted = []
    for sql in (gold, prediction):
        pretty = sqlparse.format(
            sql.strip().rstrip(";"),
            keyword_case="upper",
            strip_comments=True,
            strip_whitespace=True,
            reindent=True,
        )
        if sqlglot.parse(sql, read="sqlite") != sqlglot.parse(pretty, read="sqlite"):
            raise ValueError("SQL changed in formatting")
        for value in ids:
            pretty, n = re.subn(r"\b" + re.escape(value) + r"\b", "P1", pretty)
            if not n:
                raise ValueError("Patient token not aligned")
        formatted.append(pretty)
    for value in ids:
        question = re.sub(r"\b" + re.escape(value) + r"\b", "P1", question)
    return question, formatted


def catalog(path):
    from healthbench.database import connect

    with closing(connect(path)) as db:
        return {
            name: [
                f"{col} {typ}".strip()
                for col, typ in db.execute(
                    "SELECT name,type FROM pragma_table_info(?) ORDER BY cid", (name,)
                )
            ]
            for (name,) in db.execute(
                "SELECT name FROM sqlite_schema WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        }


def source():
    from .semantic import check, read_inputs

    selection = sample()
    check("preflight.sha256")
    lookup = {
        (r["dataset"], int(r["ordinal"])): code for code, (r, _) in selection.items()
    }
    cases = {}
    catalogs = {}
    for c, i, status, _, pred, post, _, _ in read_inputs():
        code = lookup.get((c.db.stem, int(i)))
        if code is None:
            continue
        r, group = selection[code]
        if r["status"] != status or r["replay"] != "stable" or code in cases:
            raise ValueError("Frozen outcome mismatch")
        if c.db not in catalogs:
            catalogs[c.db] = catalog(c.db)
        q, pair = display_pair(c.question, post(c.gold), post(pred["sql"]))
        cases[code] = dict(
            group=group,
            question=q,
            clock=c.reference_time,
            pair=pair,
            schema=catalogs[c.db],
        )
    if cases.keys() != selection.keys():
        raise ValueError("Incomplete case set")
    return cases


def allocate(cases):
    order = list(cases)
    RNG.shuffle(order)
    sides = [0, 1] * (len(order) // 2)
    if len(order) % 2:
        sides.append(RNG.randrange(2))
    RNG.shuffle(sides)
    return dict(zip(order, sides, strict=True))


def make_packet(cases, sides):
    ids = list(cases)
    RNG.shuffle(ids)
    mapping = {}
    items = []
    for code in ids:
        case = cases[code]
        token = secrets.token_hex(5).upper()
        if token in mapping:
            raise ValueError("Repeated code")
        side = sides[code]
        mapping[token] = dict(case=code, reference="AB"[side], group=case["group"])
        items.append(
            dict(
                id=token,
                question=case["question"],
                clock=case["clock"],
                schema=case["schema"],
                A=case["pair"][side],
                B=case["pair"][1 - side],
            )
        )
    return dict(
        version=VERSION, packet=secrets.token_hex(8), items=items, options=OPTIONS
    ), mapping


def render(packet):
    raw = (
        json.dumps(packet, ensure_ascii=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    template = TEMPLATE.read_text()
    if template.count("__DATA__") != 1:
        raise ValueError("Invalid form template")
    return template.replace("__DATA__", raw)


def private_dir(out):
    out = out.resolve()
    if not out.is_relative_to((ROOT / "runs").resolve()):
        raise ValueError("Private artifacts belong under runs/")
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    return out


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    path.chmod(0o600)


def issue(out, cases, roles):
    out = private_dir(out)
    key = {"version": VERSION, "manifest": MANIFEST, "files": {}, "packets": {}}
    sides = allocate(cases)
    training = render(make_packet(demo(), {"practice": 0})[0])
    for role in roles:
        packet, mapping = make_packet(cases, sides)
        path = out / f"{role}.html"
        path.write_text(render(packet))
        path.chmod(0o600)
        key["files"][role] = dict(sha256=sha(path), packet=packet["packet"])
        if role != "treino":
            bundle = out / f"{role}.zip"
            with ZipFile(bundle, "x", compression=ZIP_DEFLATED) as z:
                z.write(path, "avaliacao.html")
                z.writestr("treino.html", training)
                z.writestr(
                    "instrucoes.txt",
                    (FOLDER / "avaliador.md")
                    .read_text()
                    .replace("**", "")
                    .replace(chr(96), "")
                    .lstrip("# "),
                )
            bundle.chmod(0o600)
            key["files"][role]["zip"] = sha(bundle)
        key["packets"][packet["packet"]] = mapping
        sides = {k: 1 - v for k, v in sides.items()}
    key["sources"] = {
        p.name: sha(p)
        for p in (
            Path(__file__),
            TEMPLATE,
            FOLDER / "protocol.md",
            FOLDER / "avaliador.md",
            Path(__file__).with_name("clinical_agreement.py"),
        )
    }
    dump(out / "PRIVATE-key.json", key)
    print(f"{len(cases)} cases per form in {out}")
    return key


def demo():
    return {
        "practice": dict(
            group="demo",
            question="How many appointments were completed last month?",
            clock="2030-03-15 12:00:00",
            schema={
                "appointments": [
                    "visit_id INTEGER",
                    "status TEXT",
                    "scheduled_at TIMESTAMP",
                ]
            },
            pair=[
                "SELECT COUNT(*) FROM appointments\nWHERE status = 'completed'\n  AND scheduled_at >= '2030-02-01'\n  AND scheduled_at < '2030-03-01'",
                "SELECT COUNT(*) FROM appointments\nWHERE status = 'completed'\n  AND scheduled_at >= '2030-02-15'\n  AND scheduled_at < '2030-03-15'",
            ],
        )
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "demo"])
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.action == "demo":
        issue(args.out, demo(), ["treino"])
    else:
        issue(args.out, source(), ["R1", "R2"])


if __name__ == "__main__":
    main()
