"""Verify the v1 ablation definitions and expand the offline comparison matrix."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess

from .tracking import BASE, ROOT, checksum, label, read

SPEC = BASE / "ablation/v1"
SNAPSHOT = "f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727"
SOURCES = ("healthbench", "research", "requirements-lock.txt", "requirements-d1.txt")
SIH = "sihrd9"
CLINICAL = {"ehrsql", "eicu", "mimic_iii"}
GROUPS = {"b": 2, "c": 3, "d": 1, "e": 5, "f": 6, "g": 1, "h": 19}
ARMS = (
    "a",
    "b",
    *(f"{k}{i}" for k, n in GROUPS.items() for i in range(1, n + 1)),
)
REUSE = {
    "d1": "c3.raw",
    "g1": "c3.raw",
    "h3": "h2.raw",
    **{f"h{i}": "h10.raw" for i in range(11, 15)},
    **{f"h{i}": "h14.final" for i in (15, 18, 19)},
}


def stamp(value):
    return sha256(
        json.dumps(
            value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def validate(variants):
    if tuple(v["id"] for v in variants) != ARMS:
        raise ValueError("Missing, duplicated or unordered variant")
    seen = set()
    for v in variants:
        arm = v["id"]
        if (arm != "a" and v["controle"] not in seen) or (arm == "a" and v["controle"]):
            raise ValueError(f"Invalid comparison for {arm}")
        if v["reuso"] != REUSE.get(arm, ""):
            raise ValueError(f"Invalid input stage for {arm}")
        if not 0 <= int(v["min"]) <= int(v["max"]) <= 2 or not all(
            v[k] for k in ("modulo", "componente", "hipotese", "limite")
        ):
            raise ValueError(f"Invalid specification for {arm}")
        seen.add(arm)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def verify_snapshot(lock):
    # Restrict the check to the frozen snapshot. Future variants may add files.
    names = (
        git("ls-tree", "-r", "--name-only", SNAPSHOT, "--", *SOURCES)
        .decode()
        .splitlines()
    )
    if set(names) != set(lock["files"]):
        raise ValueError("Incomplete source snapshot")
    for name in names:
        if sha256(git("show", f"{SNAPSHOT}:{name}")).hexdigest() != lock["files"][name]:
            raise ValueError(f"Snapshot mismatch: {name}")
    for item in lock["variants"].values():
        path = item["module"]
        if git("show", item["historical_commit"] + ":" + path) != git(
            "show", SNAPSHOT + ":" + path
        ):
            raise ValueError(f"Historical module drift: {path}")


def verify_inventory(path, expected):
    if json.loads(path.read_text()) != expected:
        raise ValueError("Changed private inventory")
    for name, item in expected.items():
        local = path.parent / name / "evaluation.json"
        if checksum(local) != item["evaluation"]:
            raise ValueError(f"Changed private alignment: {name}")
        keys = json.loads(local.read_text())
        if (
            len(set(keys["keys"])) != item["n"]
            or len(keys["keys"]) != item["n"]
            or len(keys["development"]) != item["n"]
            or sum(keys["development"]) != 100
        ):
            raise ValueError(f"Invalid private alignment: {name}")


def condition(arm, dataset):
    if arm == "f6" and dataset != SIH:
        return "sem dicionário F.6"
    if arm == "h7" and dataset in CLINICAL:
        return "repetição de D.1"
    if arm == "h4" and dataset == SIH:
        return "repetição de E.1"
    if arm in {"e3", "e5"} and dataset != SIH:
        return "verificar vocabulário público"
    if arm == "g1":
        return "adaptar revisão ao Luna"
    if arm.startswith("h"):
        return "ampliar lote H"
    if dataset == SIH and arm in {"a", "b", "b1", "b2", "c1", "c2"}:
        return "adaptar dialeto"
    if dataset != SIH and arm.startswith(("e", "f")):
        return "alinhar candidatos SQLite"
    return "protocolo integral histórico"


def matrix(variants, inventory, versions, study_names):
    # Later full runs belong to the live index, never to the v1 coverage baseline.
    history = [
        row for row in read(BASE / "resultados.csv") if row["estudo"] in study_names
    ]
    for v in variants:
        arm = v["id"]
        for name, d in inventory.items():
            totals = [
                x
                for x in history
                if x["modelo"] == "Luna"
                and x["modo"] in {"", "published", "séries"}
                and x["grupo"] in {"SQLite", "SIHRD9"}
                and x["variante"] == label(arm)
                and x["conjunto"] == name
                and x["acertos"]
                and int(x["respondiveis"]) == d["answerable"]
                and int(x["irrespondiveis"]) + d["answerable"] == d["n"]
            ]
            control = "f6" if arm == "h1" and name == SIH else v["controle"]
            yield dict(
                version=arm + "@1",
                dataset=name,
                engine="DuckDB" if name == SIH else "SQLite",
                n=d["n"],
                answerable=d["answerable"],
                unanswerable=d["n"] - d["answerable"],
                development=d["development"],
                other=d["n"] - d["development"],
                control=control,
                reuse=v["reuso"],
                condition=condition(arm, name),
                historical_luna=totals[0]["fonte"] if totals else "",
                line=totals[0]["linha"] if totals else "",
                definition=versions[arm]["sha256"],
            )


def versions(variants, source_hash, study_names):
    registry = {row["estudo"]: row for row in read(BASE / "registro.csv")}
    studies = [registry[name] for name in study_names]
    data = {}
    for v in variants:
        arm = v["id"]
        study = next(s for s in studies if arm in s["variantes"].split())
        path = BASE / study["estudo"]
        protocol = path / "protocol.md"
        if not protocol.exists():
            protocol = path / "README.md"
        data[arm] = dict(
            module="healthbench/" + v["modulo"] + ".py",
            historical_commit=study["commit_resultado"],
            protocol=str(protocol.relative_to(ROOT)),
            protocol_sha256=checksum(protocol),
            sha256=stamp([arm + "@1", v, source_hash, checksum(protocol)]),
        )
    return data


def csv_text(rows):
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()


def verify(check_git=False, inventory_path=None, checkout=False):
    lock = json.loads((SPEC / "lock.json").read_text())
    if lock["snapshot"] != SNAPSHOT:
        raise ValueError("Unexpected snapshot")
    for name, digest in lock["files"].items():
        if checkout and checksum(ROOT / name) != digest:
            raise ValueError(f"Source drift: {name}. Use the frozen checkout.")
    if check_git:
        verify_snapshot(lock)
    if checkout:
        unexpected = {
            str(f.relative_to(ROOT)) for f in (ROOT / "healthbench").rglob("*.py")
        } - set(lock["files"])
        if unexpected:
            raise ValueError(f"Extra agent modules: {unexpected}")
    variants = read(SPEC / "variants.csv")
    validate(variants)
    inventory = json.loads((SPEC / "population.json").read_text())
    if inventory_path:
        verify_inventory(inventory_path, inventory)
    for name, digest in lock["inputs"].items():
        if checksum(ROOT / name) != digest:
            raise ValueError(f"Protocol drift: {name}")
    studies = lock["studies"]
    hashes = versions(
        variants, stamp([lock["files"], lock["inputs"], studies]), studies
    )
    if hashes != lock["variants"]:
        raise ValueError("Changed variant contract")
    rows = list(matrix(variants, inventory, hashes, studies))
    if csv_text(rows) != (SPEC / "matrix.csv").read_text():
        raise ValueError("Matrix drift")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", action="store_true")
    parser.add_argument("--inventory", type=Path)
    parser.add_argument(
        "--checkout",
        action="store_true",
        help="Require a matching working copy of all frozen files",
    )
    args = parser.parse_args()
    rows = verify(args.git, args.inventory, args.checkout)
    print(
        len(ARMS),
        "variants",
        len(rows),
        "cells",
        sum(x["n"] for x in rows),
        "planned comparisons with references",
    )
    print(sum(bool(x["historical_luna"]) for x in rows), "historical full Luna cells")
    print(Counter(x["condition"] for x in rows))
