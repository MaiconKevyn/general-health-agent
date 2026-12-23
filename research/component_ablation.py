"""Rebuild paired component contrasts from public development outcomes only."""

import argparse
from collections import Counter
from hashlib import sha256
import json

from . import h21_tables as ledger
from . import source_control_tables as sources
from .h1_tables import EXPECTED, HITS
from .semantics_tables import rows
from .tables import csv_bytes

V2 = sources.STUDY.parent
STUDY = V2.parent / "components"
# Separate exploratory comparators from the pre-existing v2 directions.
EXTRA = (
    ("RQ1", "b1", "b", "sqlite", "Entidade e formato da resposta"),
    ("RQ1", "c1", "b1", "sqlite", "Projeção"),
    ("RQ1", "c2", "b1", "sqlite", "Ranking e desempate"),
    ("RQ1", "c3", "b1", "sqlite", "Projeção e ranking"),
    ("RQ2", "b2", "b1", "sqlite", "Plano estruturado com SQL"),
    ("RQ2", "e2", "d1", "sih", "Chaves e relações candidatas"),
    ("RQ2", "e3", "d1", "sih", "Busca aproximada de códigos e texto"),
    ("RQ2", "e4", "d1", "sih", "Faixas e ordem temporal"),
    ("RQ2", "e5", "d1", "sih", "Pacote de descoberta"),
    ("RQ2", "f1", "e1", "sih", "Perfis condicionais"),
    ("RQ2", "f2", "e1", "sih", "Contrastes e interpretações"),
    ("RQ2", "f3", "e1", "sih", "Plano de seis campos e contexto"),
    ("RQ2", "f5", "f3", "sih", "Ausência e escala"),
    ("RQ3", "f6", "f3", "sih", "Dicionário no planejamento"),
    ("RQ2", "h1", "f6", "sih", "Plano temporal"),
    ("RQ2", "h1", "f3", "sqlite", "Plano temporal"),
    ("RQ2", "h2", "h1", "all", "Ativação temporal condicional"),
    (
        "RQ4",
        "h3",
        "draft",
        "all",
        "Sondagem de cobertura e revisão sobre o próprio rascunho",
    ),
    ("RQ4", "h11", "h10", "all", "Revisão ampla"),
    ("RQ4", "h12", "h10", "all", "Revisão seletiva e proteção da projeção"),
    ("RQ4", "h13", "h12", "all", "Conflitos e alternativas"),
    ("RQ4", "h15", "h14", "all", "Revisão de agregações e junções"),
    ("RQ2", "h17", "h14", "all", "Cardinalidade com SQL direto"),
    ("RQ2", "h16", "h17", "all", "Plano e formato com cardinalidade"),
    ("RQ4", "h18", "h14", "all", "Sondagem de cardinalidade após geração"),
    ("RQ4", "h19", "h14", "all", "Validação da resposta esperada"),
    ("RQ4", "h20", "h14_nodoc", "all", "Teste de hipóteses locais"),
    ("RQ4", "h21", "h14_nodoc", "all", "Seleção entre dois SQL completos"),
    ("RQ3", "h7", "d1", "documented", "Dicionário simples"),
    ("RQ3", "h8", "d1", "all", "Descrições induzidas na base simples"),
    ("RQ3", "h10", "d1", "all", "Pacote do catálogo e recuperação"),
    ("RQ4", "h14", "h7", "documented", "Sistema completo contra dicionário simples"),
    (
        "RQ5",
        "h14_nodoc",
        "h8",
        "documented",
        "Cadeia sem documentação contra indução simples",
    ),
    (
        "RQ5",
        "h14",
        "h8",
        "undocumented",
        "Cadeia sem documentação contra indução simples",
    ),
    ("RQ2", "h5", "d1", "all", "Planejamento temporal condicional"),
    ("RQ2", "h6", "d1", "all", "Declaração e verificação da projeção"),
    ("RQ2", "h9", "d1", "all", "Planejamento e sondagens antes do SQL"),
)
# Remaining gaps in the fixed Luna sample.
GAPS = {
    **{("f4", "f3", d): "rodar_f4" for d in EXPECTED if d != "sihrd9"},
    **{("g1", "d1", d): "rodar_g1_luna" for d in EXPECTED},
}


def merge_sihrd9(group, outcomes):
    # The legacy C.3 column was a copy of D.1. Require independently audited scores.
    for item, observed in zip(group, outcomes, strict=True):
        if (
            item["pair"] != observed["pair"]
            or item["d1"] != observed["d1"]
            or observed["c3"] != observed["d1"]
            or observed["validation"] not in {"skipped", "unchanged"}
            or observed["candidates"] not in {"0", "1"}
            or not observed["a"]
            or not observed["b"]
        ):
            raise ValueError("SIHRD9 outcome drift")
        item.update(
            {k: observed[k] for k in ("a", "b", "c3", "candidates", "validation")}
        )


def sample():
    """Check the registered sample and verify all upstream public receipts."""
    manifest = json.loads((sources.STUDY / "receipts.json").read_text())
    if (manifest["model"], manifest["rep"]) != ("gpt-6-luna", 1):
        raise ValueError("Wrong model or repetition")
    ledger.verify()
    data = ledger.baseline()
    for item, trace in zip(data, rows(ledger.STUDY / "paired.csv"), strict=True):
        ledger.validate(item, trace)
    grouped = {d: [r for r in data if r["dataset"] == d] for d in EXPECTED}
    if len(data) != 600:
        raise ValueError("Wrong population")
    for d, group in grouped.items():
        if [int(r["pair"]) for r in group] != list(range(1, 101)):
            raise ValueError(f"Misaligned sample: {d}")
        if Counter(r["answerable"] for r in group) != Counter(
            {"1": EXPECTED[d], "0": 100 - EXPECTED[d]}
        ):
            raise ValueError(f"Wrong strata: {d}")
    path = STUDY / "sihrd9.csv"
    if (
        sha256(path.read_bytes()).hexdigest()
        != "ec5ba3723441532ee7c9786a9c11ac92382666fa831670e078a7e3dcc0a259f4"
    ):
        raise ValueError("SIHRD9 receipt drift")
    merge_sihrd9(grouped["sihrd9"], rows(path))
    return grouped


def definitions():
    for pair in rows(V2 / "contrasts.csv"):
        yield (
            "v2",
            *(pair[k] for k in ("rq", "intervention", "control", "scope", "question")),
        )
    for pair in EXTRA:
        yield "exploratory", *pair


def compare(grouped):
    scopes = {
        "all": set(EXPECTED),
        "documented": set(sources.DOCS),
        "undocumented": set(EXPECTED) - set(sources.DOCS),
        "sih": {"sihrd9"},
        "sqlite": set(EXPECTED) - {"sihrd9"},
    }
    for family, rq, arm, control, scope, question in definitions():
        for d, group in grouped.items():
            if d not in scopes[scope]:
                continue
            gap = GAPS.get((arm, control, d))
            # The historical D.1 validator acted on C.3r in three SQLite datasets.
            raw = (
                "c3r" if arm == "d1" and d in {"ehrsql", "spider", "bird"} else control
            )
            if raw == "h14_nodoc" and d not in sources.DOCS:
                raw = "h14"
            a = [r for r in group if r["answerable"] == "1"]
            u = [r for r in group if r["answerable"] == "0"]
            result = dict(
                family=family,
                rq=rq,
                dataset=d,
                arm=arm,
                control=control,
                observed_control="" if gap else raw,
                status=gap or "disponivel",
                answerable=len(a),
                unanswerable=len(u),
                hits="",
                control_hits="",
                gains="",
                losses="",
                delta_pp="",
                refused="",
                control_refused="",
                refusal_gains="",
                refusal_losses="",
                scope=scope,
                question=question,
            )
            if not gap:
                if any(not r.get(k) for r in group for k in (arm, raw)):
                    raise ValueError(f"Unmapped gap: {d} {arm} {raw}")
                pair = sources.contrast(d, a, u, arm, raw)
                result.update(
                    hits=sum(r[arm] in HITS for r in a),
                    control_hits=sum(r[raw] in HITS for r in a),
                )
                for k in ("gains", "losses", "delta_pp"):
                    result[k] = pair[k]
                if u:
                    result.update(
                        refused=sum(r[arm] in sources.REFUSAL for r in u),
                        control_refused=sum(r[raw] in sources.REFUSAL for r in u),
                    )
                    for k in ("refusal_gains", "refusal_losses"):
                        result[k] = pair[k]
            yield result


def interactions(grouped):
    """Within-question differences of EX effects, both factors on the same base."""
    for name, datasets, arms in (
        (
            "documentacao_revisao",
            sources.DOCS,
            ("h14", "h10", "h14_nodoc", "h10_nodoc"),
        ),
        (
            "projecao_ranking",
            tuple(d for d in EXPECTED if d != "sihrd9"),
            ("c3", "c1", "c2", "b1"),
        ),
    ):
        for d in datasets:
            a = [r for r in grouped[d] if r["answerable"] == "1"]
            if any(not r.get(k) for r in a for k in arms):
                raise ValueError("Incomplete factorial")
            x, y, z, b = [sum(r[k] in HITS for r in a) for k in arms]
            yield dict(
                component_pair=name,
                dataset=d,
                n=len(a),
                both=x,
                first_only=y,
                second_only=z,
                neither=b,
                interaction_pp=f"{100 * (x - y - z + b) / len(a):.4f}",
            )


def overview(matrix):
    """Render one row per comparison without pooling datasets."""
    datasets = {
        "sihrd9": "SIHRD9",
        "ehrsql": "MIMIC-IV",
        "eicu": "eICU",
        "mimic_iii": "MIMIC-III",
        "spider": "Spider",
        "bird": "BIRD",
    }
    lines = [
        "# Efeito de cada intervenção na amostra",
        "",
        "[Protocolo e fila de trabalho](README.md) · [Pares e recusas](matrix.csv) · [Interações](interactions.csv)",
        "",
        "Cada número é a diferença de EX em pontos percentuais, intervenção menos controle. "
        "Valores positivos indicam melhora. **Pendente** indica um par ausente. "
        "O traço indica que a comparação está fora do recorte da linha. "
        "Zero pode esconder ganhos e perdas de mesma magnitude.",
        "",
        "Uma passagem por condição, 100 perguntas por conjunto. A e B no SIHRD9 completam os pares históricos. "
        "N indica as respondíveis. A coluna de controle mostra a condição de referência. "
        "Para D.1, usamos a geração C.3 que de fato originou a previsão. "
        "“Com doc.” identifica os conjuntos onde existe documentação, mesmo quando o braço a omite. Nos três EHR, H.14 já opera sem documentação. "
        "As linhas que trocam uma cadeia inteira medem um efeito conjunto.",
    ]
    for family, title in (
        ("v2", "Contrastes da v2"),
        ("exploratory", "Comparações exploratórias"),
    ):
        lines += [
            "",
            "## " + title,
            "",
            "| RQ | Intervenção | Controle | "
            + " | ".join(f"{label} (N={EXPECTED[d]})" for d, label in datasets.items())
            + " |",
            "|---|---|---|" + "---:|" * len(datasets),
        ]
        grouped = {}
        for row in matrix:
            if row["family"] == family:
                suffix = {"documented": " · com doc.", "undocumented": " · EHR"}.get(
                    row["scope"], ""
                )
                key = (row["rq"] + suffix, row["arm"], row["control"])
                effect = row["delta_pp"]
                label = "**Pendente**"
                if effect:
                    delta = float(effect)
                    label = f"{delta:+.2f}".replace(".", ",") if delta else "0,00"
                grouped.setdefault(key, {})[row["dataset"]] = label
        for key, group in grouped.items():
            lines.append(
                "| " + " | ".join([*key, *(group.get(d, "—") for d in datasets)]) + " |"
            )
    return ("\n".join(lines) + "\n").encode()


def build():
    grouped = sample()
    matrix = list(compare(grouped))
    return {
        "effects.md": overview(matrix),
        "matrix.csv": csv_bytes(matrix),
        "interactions.csv": csv_bytes(list(interactions(grouped))),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write", action="store_true", help="Refresh the component tables and overview"
    )
    args = parser.parse_args()
    for name, data in build().items():
        path = STUDY / name
        if args.write:
            path.write_bytes(data)
        if path.read_bytes() != data:
            raise SystemExit(f"Stale {path}. Review inputs before --write.")
        print(name, sha256(data).hexdigest())


if __name__ == "__main__":
    main()
