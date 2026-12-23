"""Publish a local project milestone without replacing hand edits or private counters."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

from . import panel_data

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/painel-agente.html"
SOLARIS = (
    Path.home()
    / "Library/Mobile Documents/com~apple~CloudDocs/Solaris/General Agent"
    / "04 - Painel do agente.html"
)
RECEIPT = ROOT / "runs/panel-sync/last.sha256"
CAPTURE = re.compile(r"^    const capture=(?:null|\{[^\n]*\});$", re.MULTILINE)
EMPTY = "    const capture=null;"


def digest(text):
    return sha256(text.encode()).hexdigest()


def publish(source, target, previous, receipt, *, check=False):
    before = target.read_text()
    captures = CAPTURE.findall(before)
    if CAPTURE.findall(source) != [EMPTY] or len(captures) != 1:
        raise ValueError("Unexpected capture format or non-public source")
    clean = CAPTURE.sub(EMPTY, before)
    if clean == source:
        return "Sincronizado"
    if check:
        raise ValueError("Local panel differs from repository")
    last = receipt.read_text().strip() if receipt.is_file() else ""
    if clean != previous and digest(clean) != last:
        raise ValueError("Reconcile manual edits in Solaris before publishing")
    updated = source.replace(EMPTY, captures[0])
    receipt.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, mode="w", delete=False) as tmp:
        tmp.write(updated)
    path = Path(tmp.name)
    try:
        if target.read_text() != before:
            raise ValueError("Concurrent edit in Solaris")
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)
    if target.read_text() != updated:
        raise ValueError("Failed to verify local copy")
    receipt.write_text(digest(source))
    return "Atualizado"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true")
    action.add_argument(
        "--previews",
        action="store_true",
        help="Verify tabs with Playwright and refresh the Solaris previews",
    )
    args = parser.parse_args()
    previous = subprocess.check_output(
        ["git", "show", "HEAD:docs/painel-agente.html"], cwd=ROOT, text=True
    )
    before = SOURCE.read_text()
    source = panel_data.render(before)
    if source != before:
        if args.check:
            raise ValueError("Stale panel aggregates")
        if SOURCE.read_text() != before or CAPTURE.findall(source) != [EMPTY]:
            raise ValueError("Concurrent edit or private panel")
        SOURCE.write_text(source)
    print(publish(source, SOLARIS, previous, RECEIPT, check=args.check))
    if args.previews:
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                ["node", "tests/panel_preview.cjs", folder], check=True, cwd=ROOT
            )
            if SOURCE.read_text() != source:
                raise ValueError("Public panel changed while rendering")
            dest = SOLARIS.parent / "Diagramas"
            dest.mkdir(exist_ok=True)
            for image in Path(folder).glob("Painel - *.png"):
                (dest / image.name).write_bytes(image.read_bytes())


if __name__ == "__main__":
    main()
