"""Publish a local project milestone without replacing hand edits or private counters."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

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
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    previous = subprocess.check_output(
        ["git", "show", "HEAD:docs/painel-agente.html"], cwd=ROOT, text=True
    )
    print(publish(SOURCE.read_text(), SOLARIS, previous, RECEIPT, check=args.check))


if __name__ == "__main__":
    main()
