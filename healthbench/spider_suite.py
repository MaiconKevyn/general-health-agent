"""Optional offline Spider evaluation on multiple databases, without calling the LLM."""

import argparse
import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gdown

from .datasets import load
from .evaluation import equal, query, scorers
from .prepare import ROOT, RAW, digest
from .run import read, save

ARCHIVE_ID = "1mkCx2GOFIqNesD4y8TDAO1yX1QZORP5w"


def download(names):
    import zipfile
    import shutil

    zip_path = RAW / "testsuite.zip"
    if not zip_path.exists():
        gdown.download(id=ARCHIVE_ID, output=str(zip_path), use_cookies=False)
    directory = RAW / "testsuite"
    with zipfile.ZipFile(zip_path) as archive:
        for filename in archive.namelist():
            path = Path(filename)
            if (
                path.parent.name not in names
                or path.suffix != ".sqlite"
                or path.name.startswith(".")
            ):
                continue
            target = directory / path.parent.name / path.name
            target.parent.mkdir(exist_ok=True, parents=True)
            with archive.open(filename) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    return directory


def match(case, sql, databases):
    # Keep DISTINCT and actual predicted values, as in the primary Spider run.
    if not sql:
        return False
    for db in databases:
        gold = query(case, case.gold, db)
        try:
            actual = query(case, sql, db)
        except (ValueError, OverflowError, sqlite3.Error):
            return False
        if not equal(case, gold, actual):
            return False
    return True


def evaluate_suite(folder, directory=None):
    scorers()
    cases = load("spider")
    names = {c.db.stem for c in cases}
    if directory is None:
        directory = download(names)
    databases = {db: sorted((directory / db).glob("*.sqlite")) for db in names}
    missing = sorted(db for db, paths in databases.items() if len(paths) < 2)
    if missing:
        raise ValueError(f"Missing alternate database instances for {missing}")

    def score(case):
        pred = read(folder / "predictions" / f"{case.key}.json")
        if pred["key"] != case.key:
            raise ValueError("Misaligned prediction")
        return match(case, pred.get("sql"), databases[case.db.stem])

    with ThreadPoolExecutor(4) as pool:
        scores = list(pool.map(score, cases))
    report = {
        "correct": sum(scores),
        "total": len(cases),
        "accuracy_pct": 100 * sum(scores) / len(scores),
        "keep_distinct": True,
        "plug_value": False,
        "instances": {db: len(paths) for db, paths in databases.items()},
        "hashes": {
            str(p.relative_to(directory)): digest(p)
            for paths in databases.values()
            for p in paths
        },
        "results": {c.key: v for c, v in zip(cases, scores, strict=True)},
    }
    save(folder / "spider_suite.json", report)
    print(json.dumps({k: report[k] for k in ("correct", "total", "accuracy_pct")}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "runs/baseline")
    parser.add_argument(
        "--directory",
        type=Path,
        help="Existing suite directory with subfolders per database",
    )
    args = parser.parse_args()
    evaluate_suite(args.out, args.directory)
