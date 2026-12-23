"""Preview the branch in a separate Solaris folder, leaving the live capture alone."""

import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile

from . import report

PREVIEW = (
    Path.home()
    / "Library/Mobile Documents/com~apple~CloudDocs/Solaris/General Agent/Prévia - reorganizacao"
)
TITLE = "04 - Painel do agente.html"


def publish(path, data, *, check):
    previous = path.with_name(f".{path.name}.sha256")
    before = path.read_bytes() if path.exists() else None
    if before == data:
        return
    if check:
        raise ValueError(f"Outdated preview: {path.name}")
    if before is not None and (
        not previous.exists() or sha256(before).hexdigest() != previous.read_text()
    ):
        raise ValueError(f"Reconcile local edits in {path.name}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    tmp = Path(f.name)
    try:
        if (path.read_bytes() if path.exists() else None) != before:
            raise ValueError(f"Concurrent edit to {path.name}")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)
    previous.write_text(sha256(data).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--previews", action="store_true")
    args = parser.parse_args()
    for path, text in report.build():
        if path.read_text() != text:
            raise ValueError("Rebuild the public report before previewing")
    source = report.ROOT / "docs/painel-agente.html"
    data = source.read_bytes()
    goal = (
        (report.ROOT / "docs/projeto.md")
        .read_text()
        .replace("(painel-agente.html)", "(04%20-%20Painel%20do%20agente.html)")
    )
    url = "https://github.com/MaiconKevyn/general-health-agent/blob/reorganizacao/"
    goal = (
        goal.replace("](../", "](" + url)
        .replace("](exploracao.md", "](" + url + "docs/exploracao.md")
        .replace("](protocolo.md", "](" + url + "docs/protocolo.md")
    )
    publish(PREVIEW / TITLE, data, check=args.check)
    publish(PREVIEW / "00 - GOAL.md", goal.encode(), check=args.check)
    if args.previews:
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                ["node", "tests/panel_preview.cjs", folder], check=True, cwd=report.ROOT
            )
            if source.read_bytes() != data:
                raise ValueError("Panel changed during preview")
            for image in Path(folder).glob("Painel - *.png"):
                publish(
                    PREVIEW / "Diagramas" / image.name,
                    image.read_bytes(),
                    check=args.check,
                )
    print(PREVIEW)


if __name__ == "__main__":
    main()
