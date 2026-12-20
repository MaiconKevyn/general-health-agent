"""Download the pinned public releases. No credentials or model required."""

import hashlib
import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import gdown

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw"
EHR = RAW / "ehrsql/data/mimic_iv"
BIRD = RAW / "minidev/MINIDEV/dev_databases"
SPIDER = RAW / "spider_data"
REPOS = {
    "ehrsql": ("glee4810/ehrsql-2024", "f9e1aa02160d39e3f8df52bf5c69c5cf2e472499"),
    "suite": ("taoyds/test-suite-sql-eval", "e97acc546ecbee8fa27fa8dbf025ef61493a876c"),
}
FILES = {
    "spider.zip": (
        "1403EGqzIDoHMdQF4c9Bkyl7dZLZ5Wt6J",
        "00636695dabed6b5f4b8328a16b13e069a2f16591d5efcce57660669c85b121b",
    ),
    "bird.zip": (
        "13VLWIwpw5E3d5DUkMvzw7hvHE67a4XkG",
        "aeb211c0e39010bbdae3838bb5e8bd27dc446ed77495b1709f85ccc9bf67f2be",
    ),
    "bird.jsonl": (
        "https://huggingface.co/datasets/birdsql/bird_mini_dev/resolve/5b256b5a9c17478f06ed6912612e9a14d17065c8/data/mini_dev_sqlite.jsonl",
        "926af2a0d1b47e5d0d15a7aa8a34d4721007f4550a881555b6a89496b54a2606",
    ),
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check_repos():
    for name, (_, revision) in REPOS.items():

        def git(*args, name=name):
            return subprocess.check_output(
                ["git", *args], cwd=RAW / name, text=True
            ).strip()

        if git("rev-parse", "HEAD") != revision or git(
            "status", "--porcelain", "--untracked-files=no"
        ):
            raise RuntimeError(f"Unexpected revision or changes in {name}")


def extract(file, paths):
    with zipfile.ZipFile(RAW / file) as archive:
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".part")
            with (
                archive.open(path.relative_to(RAW).as_posix()) as src,
                tmp.open("wb") as out,
            ):
                shutil.copyfileobj(src, out, 1024 * 1024)
            tmp.replace(path)


def prepare():
    RAW.mkdir(parents=True, exist_ok=True)
    for name, (repo, rev) in REPOS.items():
        target = RAW / name
        if not target.exists():
            subprocess.run(["git", "init", "-q", str(target)], check=True)
            subprocess.run(
                ["git", "fetch", "--depth=1", f"https://github.com/{repo}.git", rev],
                cwd=target,
                check=True,
            )
            subprocess.run(["git", "checkout", "--detach", rev], cwd=target, check=True)
    check_repos()
    for name, (source, expected) in FILES.items():
        path = RAW / name
        if not path.exists():
            tmp = str(path) + ".download"
            if source.startswith("https://"):
                subprocess.run(
                    ["curl", "-fsSL", "--retry", "3", source, "-o", tmp], check=True
                )
            else:
                gdown.download(id=source, output=tmp, use_cookies=False)
            Path(tmp).replace(path)
        if digest(path) != expected:
            raise ValueError(f"Checksum mismatch for {path}")
    extract("spider.zip", [SPIDER / "dev.json", SPIDER / "dev_gold.sql"])
    names = {q["db_id"] for q in json.loads((SPIDER / "dev.json").read_text())}
    extract("spider.zip", [SPIDER / "database" / db / f"{db}.sqlite" for db in names])
    names = {
        json.loads(q)["db_id"] for q in (RAW / "bird.jsonl").read_text().splitlines()
    }
    extract("bird.zip", [BIRD / db / f"{db}.sqlite" for db in names])
    print("SQLite datasets ready.")


if __name__ == "__main__":
    prepare()
