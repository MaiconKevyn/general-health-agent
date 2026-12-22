"""Build the public experiment index from registered studies, without private data."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
import re

from . import h19_tables as latest

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "experiments"
REPO = "https://github.com/MaiconKevyn/general-health-agent"
SAMPLES = "Seis amostras"
DATASETS = ("sihrd9", "spider", "bird", "ehrsql", "eicu", "mimic_iii")


def read(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def register(base=BASE):
    studies = read(base / "registro.csv")
    ids = [s["estudo"] for s in studies]
    folders = {p.name for p in base.iterdir() if p.is_dir() and p.name[:4].isdigit()}
    if len(ids) != len(set(ids)) or folders != set(ids):
        raise ValueError(f"Duplicate or unregistered studies: {folders ^ set(ids)}")
    for s in studies:
        if s["grupo"] not in {SAMPLES, "SIHRD9", "SQLite", "Análises e preparação"}:
            raise ValueError(f"Unknown group: {s['grupo']}")
        folder = base / s["estudo"]
        for name in ["README.md", *s["arquivos"].split(), *s["casos"].split()]:
            if not (folder / name).is_file() or not (
                folder / name
            ).resolve().is_relative_to(folder.resolve()):
                raise ValueError(f"Missing or external artifact: {folder}/{name}")
        for run in s["pastas_locais"].split():
            if not re.fullmatch(r"[A-Za-z0-9_-]+(/[A-Za-z0-9_-]+)*", run):
                raise ValueError("Expected relative run directory")
        if s["commit_resultado"] and not re.fullmatch(
            "[a-f0-9]{40}", s["commit_resultado"]
        ):
            raise ValueError("Invalid revision")
    return studies


def label(arm):
    if arm == "c3r":
        return "C.3r"
    if arm == "draft":
        return "H.2r"
    return re.sub(r"^([a-h])(\d)", r"\1.\2", arm).upper()


def percentage(n, d):
    return f"{100 * n / d:.4f}"


def results(studies):
    """Use only new arms from cumulative tables. Keep distinct scoring modes."""
    for s in studies:
        if not s["variantes"]:
            continue
        folder = BASE / s["estudo"]
        sources = s["arquivos"].split()[:1]
        if "series.csv" in s["arquivos"].split():
            sources = s["arquivos"].split()
        expected = s["variantes"].split()
        found = set()
        for file in sources:
            path = folder / file
            digest = checksum(path)
            for line, r in enumerate(read(path), 2):
                if r.get("level", "total") != "total":
                    continue
                arm = r.get("arm", r.get("variant", "especialista"))
                if "h1_hits" in r:
                    arm = "h1"
                    r.update(
                        accepted=r["h1_hits"],
                        refused=r["h1_refused"],
                        cm=r["h1_cm"],
                        exact=r["h1_exact"],
                    )
                # H.4–H.6 also published the sampled historical controls.
                control = (
                    folder.name == "2026-12-21-h456"
                    and not arm.startswith("h")
                    and arm != "draft"
                )
                if not control:
                    if arm not in expected:
                        continue
                    found.add(arm)
                model = r.get("model", s["modelo"]).capitalize()
                if arm.startswith(("luna_", "mini_")):
                    model, arm = arm.split("_", 1)
                    model = model.capitalize()
                n = int(r.get("answerable", r.get("n")))
                correct = r.get("accepted", r.get("correct_sql", ""))
                ex = percentage(int(correct), n) if correct else ""
                if correct and not 0 <= int(correct) <= n:
                    raise ValueError(f"Invalid count at {path}:{line}")
                mode = r.get("mode", "")
                if len(sources) > 1:
                    mode = {
                        "metrics.csv": "inicial",
                        "series.csv": "séries",
                        "specialist_r1.csv": "especialista R1",
                    }[file]
                local = s["pastas_locais"].split()
                if len(local) > 1:
                    local = [local[expected.index(arm)]]
                yield dict(
                    estudo=s["estudo"],
                    etapa="controle histórico" if control else s["etapa"],
                    grupo=s["grupo"],
                    modelo=model,
                    variante=label(arm),
                    conjunto=r.get("dataset", "sihrd9"),
                    modo=mode,
                    repeticao=r.get("rep", ""),
                    respondiveis=n,
                    acertos=correct,
                    ex_pct=ex,
                    cm_pct=r.get("cm", r.get("cm_pct", "")),
                    exatos=r.get("exact", ""),
                    irrespondiveis=r.get(
                        "unanswerable", int(r["n"]) - n if "n" in r else ""
                    ),
                    recusas_corretas=r.get("refused", r.get("correct_abstention", "")),
                    relatorio=f"experiments/{folder.name}/README.md",
                    fonte=str(path.relative_to(ROOT)),
                    linha=line,
                    casos=f"experiments/{folder.name}/controls.csv"
                    if control
                    else (
                        f"experiments/{folder.name}/{s['casos']}" if s["casos"] else ""
                    ),
                    pasta_estudo="runs/" + local[0],
                    sha256=digest,
                )
        if found != set(expected):
            raise ValueError(f"Missing arms at {folder}: {set(expected) - found}")


def pct(value):
    return f"{float(value):.2f}%".replace(".", ",") if value != "" else "—"


def matrix(studies):
    metrics, *_, overall = latest.verify()
    owners = {
        a: s["estudo"]
        for s in studies
        if s["grupo"] == SAMPLES
        for a in s["variantes"].split()
    }
    controls = "2026-12-21-h456"
    cells = {(r["arm"], r["dataset"]): int(r["accepted"]) for r in metrics}
    for row in overall:
        arm = row["arm"]
        ns = [cells[arm, d] for d in DATASETS]
        if sum(ns) != int(row["accepted"]):
            raise ValueError("Aggregate differs from dataset results")
        yield (
            "| "
            + " | ".join(
                [
                    f"[{label(arm)}]({owners.get(arm, controls)}/README.md)",
                    *map(str, ns),
                    f"{row['accepted']}/{row['n']}",
                    pct(row["ex"]),
                    pct(row["cm"]),
                    f"{row['refused']}/{row['unanswerable']}",
                ]
            )
            + " |"
        )


def report(studies):
    summary = latest.STUDY.name
    yield f"""# Resultados e histórico de experimentos

[Resultados por variante e conjunto](resultados.csv) · [Registro dos {len(studies)} estudos](registro.csv) · [Procedimento de atualização](../docs/guia-experimentos-cbms.md#registro-de-experimentos)

## Luna nas seis amostras

[Seleção de 600 perguntas](2026-12-21-samples/README.md) · [Matriz completa, incluindo cobertura parcial]({summary}/metrics.csv) · [Ganhos e perdas]({summary}/overall.csv) · [Contrastes por conjunto]({summary}/contrasts.csv)

**H.14, H.15 e H.19 tiveram 353 acertos e 68 recusas corretas.** H.14 continua como referência porque as duas revisões adicionais não recuperaram acertos. H.16 teve 74 recusas corretas e 340 acertos. A escolha depende do custo atribuído às tentativas em perguntas irrespondíveis.

Cada coluna de conjunto mostra acertos sobre as respondíveis. O denominador aparece no cabeçalho. EX inclui falhas e recusas indevidas. CM é a média de correspondência de componentes SQL. O traço indica ausência de medida agregada. As amostras são de desenvolvimento e usam avaliadores diferentes. Clique na variante para abrir o estudo. C.3, D.1 e F.3 apontam para a reconstrução dos controles históricos. H.2r é o rascunho da H.3.

| Variante | SIHRD9 /100 | Spider /100 | BIRD /100 | MIMIC-IV /80 | eICU /67 | MIMIC-III /67 | Acertos | EX | CM | Recusas corretas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"""
    yield from matrix(studies)
    yield """
## Como localizar uma rodada

O título leva ao relatório do estudo. Os arquivos levam aos resultados publicados. O commit identifica a versão do primeiro arquivo de resultados registrada no índice. Cada pasta da última coluna fica sob `runs/` na máquina da coleta e está fora do Git. As pastas podem conter perguntas, SQL, respostas do provedor e relatórios privados. Os resultados públicos permitem conferir as tabelas sem baixar esses dados. Um clone sozinho não recupera os arquivos privados.

No [CSV consolidado](resultados.csv), filtre por modelo, variante, conjunto e estudo. Cada linha identifica o arquivo original, sua linha com cabeçalho contado como 1, SHA-256 e pasta do estudo. Os filtros por dificuldade e subgrupos ficam nos arquivos originais. As tabelas cumulativas entram pelas variantes do estudo. Os controles históricos das seis amostras vêm de [H.4–H.6](2026-12-21-h456/controls.csv). A coluna `pasta_estudo` indica onde a análise foi feita, inclusive quando ela reutiliza uma coleta anterior. Controles históricos, revisões, modos de pontuação e amostras sobrepostas compartilham previsões. Somar as linhas duplicaria perguntas e custos.

Luna corresponde a GPT-6 Luna, Mini a GPT-5.4 mini e Qwen a Qwen2.5-Coder 14B. `ehrsql` designa MIMIC-IV nos primeiros arquivos. Células vazias no CSV indicam medidas ausentes ou inaplicáveis."""
    intros = {
        SAMPLES: "Cada estudo avaliou as mesmas 100 perguntas por conjunto. H.11–H.14 reutilizaram rascunhos da H.10. H.15, H.18 e H.19 revisaram a saída da H.14. H.16 e H.17 fizeram novas gerações. O consumo de revisão exclui o custo das respostas reaproveitadas.",
        "SIHRD9": "Nas 400 perguntas, D.1 com Luna passou de 246 para 252 aceites ao permitir séries locais com o mesmo SQL. F.6 com dicionário chegou a 329 aceites e 303 exatos. Com Qwen, G.1 passou de 151 para 157 aceites sobre D.1. As 50 primeiras perguntas estão incluídas nas 100. A comparação com a UFMG usa uma adaptação local do zero-shot.",
        "SQLite": "O desenvolvimento reuniu 2.697 perguntas e a transferência externa, 3.578. D.1 reutiliza uma geração de C.3. O modo de normalização pode alterar o resultado sem nova inferência.",
        "Análises e preparação": "Os diagnósticos retrospectivos, a seleção e os protocolos sem coleta de respostas reais ficam separados das medições de EX.",
    }
    for group, intro in intros.items():
        yield f"""
## {group}

{intro}

| Estudo | Modelo e etapa | Arquivos | Commit | Pastas em `runs/` |
|---|---|---|---|---|"""
        for s in studies:
            if s["grupo"] != group:
                continue
            key = s["estudo"]
            links = []
            for name in [
                *s["arquivos"].split(),
                *s["casos"].split(),
                "controls.csv",
                "drafts.csv",
                "contrasts.csv",
                "usage.csv",
                "diagnosis.csv",
                "protocol.md",
                "receipts.json",
                "receipt.json",
                "manifest.json",
            ]:
                if (BASE / key / name).is_file() and name not in links:
                    links.append(name)
            files = " · ".join(f"[{Path(n).stem}]({key}/{n})" for n in links)
            folders = (
                "<br>".join(f"`{v}`" for v in s["pastas_locais"].split())
                or "Derivado público"
            )
            rev = s["commit_resultado"]
            commit = f"[{rev[:7]}]({REPO}/commit/{rev})" if rev else "Nesta versão"
            stage = " · ".join(filter(None, (s["modelo"], s["etapa"])))
            yield f"| [{s['titulo']}]({key}/README.md) | {stage} | {files} | {commit} | {folders} |"


def build(studies):
    data = list(results(studies))
    cohort = {
        (r["conjunto"], r["variante"]): int(r["acertos"])
        for r in data
        if r["grupo"] == SAMPLES
    }
    reference = {
        (r["dataset"], label(r["arm"])): int(r["accepted"])
        for r in read(latest.STUDY / "metrics.csv")
    }
    if cohort != reference or len(cohort) != sum(r["grupo"] == SAMPLES for r in data):
        raise ValueError("Incomplete or ambiguous six-dataset matrix")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=data[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
    return {
        "resultados.csv": buf.getvalue(),
        "README.md": "\n".join(report(studies)) + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Refresh only the public index and CSV"
    )
    parser.add_argument(
        "--local", action="store_true", help="Audit the private run folders separately"
    )
    args = parser.parse_args()
    studies = register()
    for name, text in build(studies).items():
        path = BASE / name
        if args.write:
            path.write_text(text, encoding="utf-8")
        elif not path.is_file() or text != path.read_text(encoding="utf-8"):
            raise SystemExit(f"Stale {name}. Run python3 -m research.tracking --write")
    print(
        f"{len(studies)} estudos, {len(read(BASE / 'resultados.csv'))} linhas de métricas."
    )
    if args.local:
        from .tracking_local import audit

        audit(studies)


if __name__ == "__main__":
    main()
