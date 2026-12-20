"""Write a self-contained, aggregate-only view of repeated clinical runs."""

import argparse
import json
from pathlib import Path

from .variability_tables import STUDY, read_rows, verify


def report(study, output):
    verify(study)
    data = {
        key: read_rows((study / f"{key}.csv").read_bytes())
        for key in ("metrics", "stability", "variation", "intervals", "switches")
    }
    template = Path(__file__).with_name("variability_view.html").read_text()
    payload = json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")
    output.parent.mkdir(exist_ok=True, parents=True)
    with output.open("x") as stream:
        stream.write(template.replace("__DATA__", payload))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--study", type=Path, default=STUDY)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    report(args.study, args.out)
