"""Opt-in local inventory. Private files never feed the published report."""

from collections import Counter
import json

from .tracking import BASE, DATASETS, ROOT, SAMPLES, checksum

RUNS = ROOT / "runs"


def count(folder, pattern, expected):
    n = sum(1 for p in folder.glob(pattern) if p.is_file() and p.stat().st_size)
    if n != expected:
        raise ValueError(f"{folder.name}/{pattern} = {n}, expected {expected}")


def compare(local, public):
    if checksum(local) != checksum(public):
        raise ValueError(
            f"{local.name} differs from {public.parent.name}/{public.name}"
        )


def manifest(folder, name, expected, digest=None):
    path = folder / (name + ".json")
    if digest and checksum(path) != digest:
        raise ValueError(f"{name} manifest drift")
    hashes = json.loads(path.read_text())
    if len(hashes) != expected:
        raise ValueError(f"{name} incomplete")
    for relative, want in hashes.items():
        item = (folder / relative).resolve()
        if not item.is_relative_to(folder.resolve()) or checksum(item) != want:
            raise ValueError(f"{name} file mismatch")
    return len(hashes)


def check_samples(folder, study):
    public = BASE / study["estudo"]
    receipt = json.loads((public / "receipts.json").read_text())
    arms = study["variantes"].split()
    third = "h3" in arms
    compare(
        folder / ("h3-paired.csv" if third else "paired.csv"), public / "paired.csv"
    )
    total = 0
    if "manifests" in receipt:
        for name, digest in receipt["manifests"].items():
            total += manifest(folder, name, 600, digest)
    else:
        expected = 1100 if "h1" in arms else 600 if third else 600 * len(arms)
        total += manifest(folder, "responses", expected, receipt.get("responses"))
    if third:
        total += manifest(folder, "review-receipts", 758)
        count(folder, "*/final/*.json", 63)
        arms = ["h2"]
    for dataset in DATASETS:
        if "h1" in arms and dataset != "sihrd9":
            count(folder / dataset / "scores", "f3-*.json", 100)
        for arm in arms:
            count(folder / dataset / "scores", f"{arm}-*.json", 100)
    return f"pares idênticos ao Git · {total} arquivos conferidos por SHA-256"


def inspect(folder, study):
    if not folder.is_dir():
        raise ValueError("missing directory")
    if study["grupo"] == SAMPLES:
        return check_samples(folder, study)
    public = BASE / study["estudo"]
    name = folder.name
    if name.startswith("baseline"):
        count(folder, "predictions/*.json", 2697)
        count(folder, "cases.csv", 1)
    elif name.startswith("transfer-"):
        for arm in study["variantes"].split():
            count(folder, f"{arm}/predictions/*.json", 3578)
            count(folder, f"scored/{arm}/*.json", 3578)
    elif name.startswith("d1-"):
        count(folder, "validated/*.json", 3578)
        count(folder, "scores/*.json", 3578)
    elif name.startswith("variability-"):
        for rep in ("r2", "r3"):
            count(folder, rep + "/predictions/*.json", 4741)
            count(folder, rep + "/scores/*.json", 4741)
    elif name.startswith("mini-"):
        count(folder, "predictions/*.json", 6275)
        count(folder, "scores/*.json", 6275)
        compare(folder / "export/metrics.csv", public / "metrics.csv")
    elif name == "verified":
        compare(folder / "metrics.csv", public / "metrics.csv")
    elif study["grupo"] == "SIHRD9":
        if name.startswith("sih-"):
            count(folder, "predictions/*.json", 400)
            count(folder, "scores/[0-9]*.json", 400)
            compare(folder / "series/metrics.csv", public / "series.csv")
        elif name.startswith(("e-", "f-", "f456-")):
            for arm in study["variantes"].split():
                count(folder, f"predictions/{arm}/*.json", 400)
                count(folder, f"scores/{arm}-*.json", 400)
            compare(folder / "aggregates/paired.csv", public / "paired.csv")
        elif name.startswith("qwen-ef"):
            n = 50 if "prefix50" in name else 100
            for arm in study["variantes"].split():
                if arm != "d1":
                    count(folder, f"predictions/{arm}/*.json", n)
                    count(folder, f"scores/{arm}-*.json", n)
        elif name.startswith("g1-"):
            for part in ("initial", "decisions", "scores"):
                count(folder, part + "/*.json", 400)
        else:
            count(
                folder, "predictions/*.json", 80 if name.startswith("qwen14-") else 800
            )
            count(folder, "scores/*.json", 20 if name.startswith("qwen14-") else 400)
        metrics = (
            "aggregates/metrics.csv"
            if (folder / "aggregates").is_dir()
            else "metrics.csv"
        )
        compare(folder / metrics, public / "metrics.csv")
    elif name.startswith("semantic-"):
        count(folder, "cases/*.json", 4741)
    elif name.startswith("robustness-"):
        count(folder, "result-*.json", 27)
    elif name == "h14-error-audit":
        compare(folder / "test/blank_trials.csv", public / "blank_trials.csv")
    elif name.startswith("hf-14b"):
        count(folder, "medicao.json", 1)
        return "piloto sintético"
    elif name.startswith("hf-samples"):
        count(folder, "requests/*/*-*.json", 6700)
        return "entradas preparadas"
    elif name == "persistent93":
        count(folder, "fichas.html", 1)
        count(folder, "replica/PRIVATE.json", 1)
        compare(folder / "initial/PRIVATE.json", folder / "replica/PRIVATE.json")
        for item in ("probes.csv", "positions.csv", "families.csv"):
            compare(folder / "replica" / item, public / item)
    elif name.startswith("clinical-review"):
        return "preparação, sem pareceres"
    else:
        return "somente pasta"
    return "artefatos conferidos"


def audit(studies):
    """Create a local navigation page, with no raw data copied into it."""
    counts = Counter()
    lines = [
        "# Arquivos privados do laboratório",
        "",
        "Acesse o [índice público](../experiments/README.md). Este inventário verifica arquivos e contagens. Não executa SQL ou inferência.",
        "",
        "| Estudo | Pasta local | Relatório local | Conferência |",
        "|---|---|---|---|",
    ]
    for s in studies:
        for relative in s["pastas_locais"].split():
            folder = RUNS / relative
            try:
                status = inspect(folder, s)
            except (OSError, ValueError) as error:
                status = "Pendente"
                print(relative, error)
            counts[status.split(" · ")[0]] += 1
            html = next(
                (
                    name
                    for name in (
                        "relatorio.html",
                        "report.html",
                        "variabilidade.html",
                        "robustez.html",
                        "fichas.html",
                    )
                    if (folder / name).is_file()
                ),
                None,
            )
            link = f"[Abrir]({relative}/{html})" if html else "—"
            lines.append(
                f"| [{s['titulo']}](../experiments/{s['estudo']}/README.md) | [{relative}]({relative}/) | {link} | {status} |"
            )
    extras = {
        "consolidado-lEX3Rw/relatorio.html": "Consolidado anterior à H.19",
        "luna-falhas-11-20261221/diagnostico.html": "Diagnóstico das 11 falhas comuns no SIHRD9",
        "h12-luna-20261221/first-score/": "H.12 · pontuação parcial preservada",
        "h15-luna-20261221-precheck/": "H.15 · verificação preliminar",
        "h16-luna-20261221-precheck/": "H.16 · verificação preliminar",
        "h78-luna-20261221-dry/": "H.7 e H.8 · ensaio local",
        "h9-luna-20261221-plan/": "H.9 · preparação do plano",
    }
    lines.extend(["", "## Materiais auxiliares fora da contagem de rodadas", ""])
    lines.extend(
        f"- [{title}]({path})"
        for path, title in extras.items()
        if (RUNS / path).exists()
    )
    if RUNS.is_dir():
        (RUNS / "indice-experimentos.md").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
    print(dict(counts))
    if counts["Pendente"]:
        raise SystemExit("Local artifacts missing or changed")
