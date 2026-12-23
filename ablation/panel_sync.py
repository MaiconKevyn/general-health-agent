"""Sync the public preview or the active Solaris panel, preserving its private capture."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

from . import report

PREVIEW = (
    Path.home()
    / "Library/Mobile Documents/com~apple~CloudDocs/Solaris/General Agent/Prévia - reorganizacao"
)
TITLE = "04 - Painel do agente.html"


CAPTURE = re.compile(rb"^    const capture=(?:null|\{[^\n]*\});$", re.M)
EMPTY = b"    const capture=null;"
BEGIN = b"<!-- healthbench:project -->"
END = b"<!-- /healthbench:project -->"


def live_panel(source, before):
    if CAPTURE.findall(source) != [EMPTY]:
        raise ValueError("Non-public source")
    if before is None:
        return source
    saved = CAPTURE.findall(before)
    if len(saved) != 1:
        raise ValueError("Unexpected local capture")
    return source.replace(EMPTY, saved[0])


def live_goal(source, before):
    section = BEGIN + b"\n" + source + b"\n" + END
    if before is None:
        return section + b"\n"
    if (
        before.count(BEGIN) != 1
        or before.count(END) != 1
        or before.index(BEGIN) >= before.index(END)
    ):
        raise ValueError("Reconcile the existing GOAL before linking the project")
    return before.split(BEGIN)[0] + section + before.split(END)[1]


def publish(path, data, *, check, transform=None):
    previous = path.with_name(f".{path.name}.sha256")
    before = path.read_bytes() if path.exists() else None
    if transform:
        data = transform(data, before)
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
    parser.add_argument(
        "--active",
        action="store_true",
        help="Update Solaris instead of the isolated preview",
    )
    args = parser.parse_args()
    target = PREVIEW.parent if args.active else PREVIEW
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
    url = "https://github.com/MaiconKevyn/general-health-agent/blob/main/"
    goal = (
        goal.replace("](../", "](" + url)
        .replace("](decisoes.md", "](" + url + "docs/decisoes.md")
        .replace("](exploracao.md", "](" + url + "docs/exploracao.md")
        .replace("](protocolo.md", "](" + url + "docs/protocolo.md")
    )
    publish(
        target / TITLE,
        data,
        check=args.check,
        transform=live_panel if args.active else None,
    )
    publish(
        target / "00 - GOAL.md",
        goal.encode(),
        check=args.check,
        transform=live_goal if args.active else None,
    )
    if args.previews:
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(
                ["node", "tests/panel_preview.cjs", folder], check=True, cwd=report.ROOT
            )
            if source.read_bytes() != data:
                raise ValueError("Panel changed during preview")
            for image in Path(folder).glob("Painel - *.png"):
                publish(
                    target / "Diagramas" / image.name,
                    image.read_bytes(),
                    check=args.check,
                )
    print(target)


if __name__ == "__main__":
    main()
