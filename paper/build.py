"""Compile the same two sources for Solaris and Overleaf without modifying them."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

HERE = Path(__file__).resolve().parent


def check_references(aux, bbl):
    """IEEEtran numbers references in order of first citation."""
    groups = re.findall(r"\\citation\{([^}]+)\}", aux)
    cited = dict.fromkeys(key for group in groups for key in group.split(","))
    cited.pop("ieeecontrol", None)  # IEEEtranBSTCTL configures the style.
    items = re.findall(r"\\bibitem\{([^}]+)\}", bbl)
    if not items or items != list(cited):
        raise ValueError("BibTeX entries do not match the citation order")
    return len(items)


def compile_project(folder):
    subprocess.run(
        ["tectonic", "--untrusted", "--keep-intermediates", "--keep-logs", "main.tex"],
        cwd=folder,
        check=True,
    )
    log = (folder / "main.log").read_text(errors="replace")
    if re.search(
        r"undefined (?:references|citations)|(?:Citation|Reference).*undefined|Overfull \\[hv]box|Missing character:",
        log,
        re.I,
    ):
        raise ValueError("Check LaTeX warnings")
    blg = (folder / "main.blg").read_text()
    if "references.bib" not in blg or "Warning--" in blg or "error message" in blg:
        raise ValueError(blg)
    return check_references(
        (folder / "main.aux").read_text(), (folder / "main.bbl").read_text()
    )


def build(out, source=HERE):
    sources = {
        name: (source / name).read_bytes() for name in ("main.tex", "references.bib")
    }
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for name, content in sources.items():
            (work / name).write_bytes(content)
        count = compile_project(work)
        if any((source / name).read_bytes() != data for name, data in sources.items()):
            raise ValueError("Sources changed during compilation")
        out.mkdir(exist_ok=True, parents=True)
        shutil.copyfile(work / "main.pdf", out / "main.pdf")
        with ZipFile(out / "overleaf.zip", "w", compression=ZIP_DEFLATED) as package:
            for name, content in sources.items():
                package.writestr(name, content)
    print(f"Verified {count} references. PDF and ZIP in {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--paper", choices=("original", "generalization"), default="original"
    )
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    source = HERE / "generalization" if args.paper == "generalization" else HERE
    name = "paper-generalization" if args.paper == "generalization" else "paper-build"
    build(args.out or HERE.parent / "runs" / name, source)
