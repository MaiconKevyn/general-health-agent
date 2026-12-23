"""Audit P9.1 with the published verifier, without changing the active checkout."""

import argparse
from contextlib import contextmanager
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from . import report
from .families import FROZEN


# Full receipts of the choices recorded before confirmation (see docs/decisoes.md).
VOTE_HASHES = {
    "mimic_iii": "12dee30446098e6cbd5abc13fa30c5d5fcaf807e5de5a472ef1d9a2ab5f90185",
    "sihrd9": "7a5cfb454b9406de597e773f61034083fa426861c328b87c6d70347119c1e6b0",
    "spider": "f70fe6461b5dbcadddea3ecbb5b960b351cf7d8e2fca6de8129b2250898d0f48",
}


# The closing report was published on main after the vote protocol was frozen.
CLOSING = "a2df9aac5ed7ea9b7911e19c12899955a020c825"


@contextmanager
def historical(revision):
    archive = subprocess.check_output(
        [
            "git",
            "archive",
            revision,
            "healthbench_lab",
            "healthbench",
            "research",
            "experiments",
        ],
        cwd=report.ROOT,
    )
    with tempfile.TemporaryDirectory() as work:
        with tarfile.open(fileobj=BytesIO(archive)) as tree:
            tree.extractall(work, filter="data")
        yield Path(work)


def verify(folder, inventory):
    """Use the pinned protocol's seals, population, masks and summary checks.

    Run the historical code in a separate interpreter. No preparation, generation
    or scoring. The historical reader opens the journal in read-only mode.
    """
    if not (folder / "summary.json").is_file():
        raise ValueError("P9.1 incomplete")
    if inventory.name == "inventory.json" and inventory.is_file():
        inventory = inventory.parent
    with historical(FROZEN) as work:
        checked = subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                """
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from research.priority9_review import review
from research.vote_rule import rule, PRIORITY
folder, inventory = map(Path, sys.argv[1:])
review(folder, inventory)
print(json.dumps(dict(identity=json.loads((folder / "summary.json").read_text())["protocol"],
                      rule=rule(), priority=PRIORITY)))
""",
                str(folder.resolve()),
                str(inventory.resolve()),
            ],
            cwd=work,
            text=True,
            stdout=subprocess.PIPE,
            check=True,
        )
    return json.loads(checked.stdout)


def load_votes(directory: Path, audit, positions):
    """Validate all planned choices before exposing scores to the exporter."""
    if not set(report.VOTE_REQUIRED) <= positions.keys():
        raise ValueError("Missing confirmation population")
    votes = {}
    for name, population in positions.items():
        path = directory / f"{name}.json"
        if not path.is_file() and name not in report.VOTE_REQUIRED:
            continue
        if not path.is_file():
            raise ValueError(f"Missing frozen vote: {name}")
        raw = path.read_bytes()
        if (
            name in report.VOTE_REQUIRED
            and sha256(raw).hexdigest() != VOTE_HASHES[name]
        ):
            raise ValueError(f"Changed frozen choices: {name}")
        body = json.loads(raw)
        arms = audit["priority"][name]
        rows = body["rows"]
        if (
            body["rule"] != audit["rule"]
            or body["journal"] != audit["identity"]
            or body["dataset"] != name
            or len(rows) != len(population)
            or any(
                row["winner"] not in arms
                or not 0 <= row["votes"] <= row["valid"] <= len(arms)
                or (row["votes"] == 0 and (row["valid"] or row["winner"] != arms[0]))
                for row in rows
            )
        ):
            raise ValueError(f"Invalid frozen vote: {name}")
        votes[name] = rows
    return votes


def check_report(folder, inventory):
    """Rebuild the four original exports, using the original shared-family design."""
    with historical(CLOSING) as work:
        (work / "data").symlink_to(report.ROOT / "data", target_is_directory=True)
        output = work / "published"
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-B",
                "-c",
                "import runpy, sys; sys.path.insert(0, '.'); runpy.run_module('research.priority9_export', run_name='__main__')",
                str(folder.resolve()),
                str(inventory.resolve()),
                str(output),
            ],
            cwd=work,
            check=True,
        )
        for name in ("metrics.csv", "contrasts.csv", "costs.csv", "rq5.csv"):
            if (output / name).read_bytes() != (
                report.RESULTS / "p91" / name
            ).read_bytes():
                raise ValueError(f"Changed P9.1 export: {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=check_report.__doc__)
    parser.add_argument("journal", type=Path)
    parser.add_argument("--inventory", type=Path, required=True)
    args = parser.parse_args()
    check_report(args.journal, args.inventory)
    print("P9.1 conferida")
