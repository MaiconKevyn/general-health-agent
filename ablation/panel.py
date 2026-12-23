"""Render docs/painel-agente.html from the same tables the paper uses."""

from collections import defaultdict
from html import escape
import json
from pathlib import Path

NAMES = dict(
    a="A",
    b="B",
    c3="C.3",
    d1="D.1",
    h7="H.7",
    h8="H.8",
    h10="H.10",
    h10_nodoc="H.10 sem doc.",
    h14="H.14",
    h14_nodoc="H.14 sem doc.",
    h14_noind="H.14 sem indução",
    cpt_ni="CPT.NI",
    cpt_none="CPT.NONE",
    cpt_noval="CPT.NOVAL",
    cpt_noground="CPT.NOGROUND",
    repair="Correção",
    vote="Voto",
    **{
        "investigation-v3b": "Correção protegida",
        "investigation-v3b-structural": "Fila estrutural",
        "investigation-v3b-permissive": "Correção permissiva",
        "investigation-v3": "Diagnóstico com observações",
        "investigation-v3-control": "Diagnóstico estrutural",
        "investigation-v2": "Reconstrução",
        "investigation-v2-control": "Reconstrução sem observação",
        "investigation-v1": "Investigação",
        "investigation-control": "Controle sem observação",
        "focus-v1": "Seleção",
        "confidence-v1": "Confiança",
        "selected-draft": "Rascunho sem candidatos",
        "selected-v1": "Seleção v1",
    },
)
SCOPES = dict(sample="100 perguntas fixas por conjunto", full="população integral")
POPULATIONS = {
    "health": "Quatro de saúde",
    "ehr": "Três EHR",
    "confirmation": "MIMIC-III e SIHRD9",
}


def label(config):
    return NAMES.get(config, f"{config[0].upper()}.{config[1:]}")


def number(value, digits=1):
    if value == "":
        return "—"
    value = round(float(value), digits)
    text = f"{value:+.{digits}f}" if value else f"{0:.{digits}f}"
    return text.replace(".", ",").replace("-", "−")


def tone(value):
    value = float(value or 0)
    return "up" if value > 0 else "down" if value < 0 else ""


def table(head, rows):
    """Cells are plain text, or (text, class) for numbers."""

    def cell(tag, value):
        text, css = value if isinstance(value, tuple) else (value, "")
        css = f' class="{css}"' if css else ""
        return f"<{tag}{css}>{escape(str(text))}</{tag}>"

    lines = ["<tr>" + "".join(cell("th", v) for v in head) + "</tr>"]
    lines += ["<tr>" + "".join(cell("td", v) for v in r) + "</tr>" for r in rows]
    return (
        '<div class="table"><table class="matrix">\n'
        + "\n".join(lines)
        + "\n</table></div>"
    )


def signed(value, digits=1):
    return number(value, digits), f"n {tone(value)}".strip()


def tables(components, effects, contrasts, runs, labels):
    parts = [
        '<section class="panel"><div class="top"><h3>Decisões por componente</h3></div>'
        + table(
            ("Componente", "Pergunta", "Contraste", "Decisão", "Evidência"),
            [
                (
                    r["component"],
                    r["rq"],
                    f"{label(r['on'])} − {label(r['off'])}",
                    r["decision"],
                    r["evidence"],
                )
                for r in components
            ],
        )
        + "</section>",
    ]
    for run in runs:
        name = run["run"]
        title = {
            "protection-health": "Fase B · 70 vagas em saúde",
            "protection": "Fase B · 89 vagas nos seis conjuntos",
        }.get(name, "Coleta " + name)
        rows = [r for r in effects if r["run"] == name]
        body = table(
            (
                "Pergunta",
                "Contraste",
                "População",
                ("EX, pontos", "n"),
                ("IC 95%", "n"),
                ("Recusas", "n"),
            ),
            [
                (
                    r["rq"],
                    f"{label(r['intervention'])} − {label(r['control'])}",
                    POPULATIONS[r["population"]]
                    + (" · " + r["vote_decision"] if r["vote_decision"] else ""),
                    signed(r["delta_pp"], 2),
                    (f"{number(r['low'], 2)} a {number(r['high'], 2)}", "n"),
                    signed(r["refusal_pp"], 2),
                )
                for r in rows
            ],
        )
        grid = defaultdict(dict)
        for r in contrasts:
            if r["run"] == name and r["family"] != "exploratory":
                grid[
                    r["intervention"],
                    r["control"],
                    r["population"] if r["intervention"] == "vote" else "",
                ][r["dataset"]] = r
        vote_label = {
            "": "",
            "confirmation": " · confirmação",
            "secondary": " · secundário",
            "exploratory": " · exploratório",
        }
        cells = table(
            ("Contraste", *((v, "n") for v in labels.values())),
            [
                (
                    f"{label(a)} − {label(b)}" + vote_label[population],
                    *(
                        signed(found[d]["delta_pp"]) if d in found else ("—", "n")
                        for d in labels
                    ),
                )
                for (a, b, population), found in grid.items()
            ],
        )
        parts.append(
            f'<section class="panel"><div class="top"><h3>{escape(title)}</h3><p>{escape(run["date"])} · '
            f"{escape(run['model'])} · {SCOPES[run['scope']]}. Média com peso igual. "
            "Intervalos por família. EX e recusas corretas em pontos percentuais.</p></div>"
            f'{body}</section><section class="panel"><div class="top"><h3>Diferença de EX por conjunto · '
            f"{escape(title)}</h3></div>{cells}</section>"
        )
    return "\n".join(parts)


def aggregates(development, full, definitions, scopes, contrasts, labels):
    """Keep the historical sample separate from the full run."""
    pairs = {}
    history = {
        key: {} for key in ("f5", "f6", "h15", "h16", "h17", "h18", "h19", "h20", "h21")
    }
    for d in definitions:
        if d["family"] == "paper":
            key = " ".join(d[k] for k in ("rq", "intervention", "control", "scope"))
            pending = {"g1": "rodar_g1_luna", "f4": "rodar_f4"}.get(d["intervention"])
            pairs[key] = dict.fromkeys(scopes[d["scope"]], pending)
    for r in contrasts:
        if r["run"] != development.name:
            continue
        dataset, arm = r["dataset"], r["intervention"]
        values = [
            int(r[k])
            for k in ("gains", "losses", "n", "refusal_gains", "refusal_losses")
            if r[k] != ""
        ]
        if r["family"] == "paper":
            key = " ".join(
                r[k] for k in ("rq", "intervention", "control", "population")
            )
            pairs[key][dataset] = values
        elif arm in history:
            history[arm][dataset] = [r["observed"].split("-")[1], *values[:3]]
    if len(pairs) != 17 or any(None in row.values() for row in pairs.values()):
        raise ValueError("Incomplete development matrix")

    def counts(name, arm, run=development):
        config = run.resolve(name, arm)
        if arm == "c3r":
            config = run.resolve(name, "c3", "d1")
        rows = list(run.cells[name, config].values())
        if run is development and len(rows) != 100:
            raise ValueError(f"Incomplete development cell: {name} {arm}")
        totals = []
        for flag in ("1", "0"):
            subset = [int(r["correct"]) for r in rows if r["answerable"] == flag]
            totals.extend([len(subset), sum(subset)])
        return totals

    scoreboard = {
        name: dict(
            h10=counts(name, "h10_nodoc"), d1=counts(name, "d1"), h8=counts(name, "h8")
        )
        for name in labels
    }
    integral = {
        name: dict(
            h10=counts(name, "h10_nodoc", full),
            d1=counts(name, "d1", full),
            h8=counts(name, "h8", full),
        )
        for name in labels
    }
    rq1 = []
    order = [
        *scopes["sih"],
        *scopes["undocumented"],
        "health",
        "spider",
        "bird",
        "refused",
    ]
    for key in order:
        title = (labels | {"health": "Saúde", "refused": "Recusas"})[key]
        sets = [key] if key in labels else scopes["sih"] + scopes["undocumented"]
        i = 2 if key == "refused" else 0
        denom = sum(scoreboard[n]["d1"][i] for n in sets)
        rq1.append(
            [
                title,
                denom,
                *[
                    sum(counts(n, arm)[i + 1] for n in sets)
                    for arm in ("a", "b", "c3", "c3r", "d1")
                ],
            ]
        )
    return dict(
        pairs=pairs,
        scoreboard=scoreboard,
        integral=integral,
        explored=history,
        rq1Rows=rq1,
    )


def selection_board(contrasts, effects, labels):
    """Build the three columns from paired counts, never from a partial run."""
    rows = [r for r in contrasts if r["run"] == "selection"]
    if not rows:
        return None
    main = {
        r["dataset"]: r
        for r in rows
        if r["intervention"] == "selected-v1" and r["control"] == "d1"
    }
    before = {r["dataset"]: r for r in rows if r["intervention"] == "selected-draft"}
    if main.keys() != labels.keys() or before.keys() != labels.keys():
        raise ValueError("Incomplete selection board")
    (effect,) = [
        r
        for r in effects
        if r["run"] == "selection" and r["rq"] == "RQ5" and r["population"] == "health"
    ]
    data = {}
    for name, row in main.items():
        draft = before[name]
        if any(row[k] != draft[k] for k in ("n", "old", "refusal_n", "refusal_old")):
            raise ValueError("Different reference for selection")
        data[name] = {
            k: [r["n"], r[arm], r["refusal_n"] or 0, r["refusal_" + arm] or 0]
            for k, r, arm in (
                ("d1", row, "old"),
                ("draft", draft, "new"),
                ("final", row, "new"),
            )
        }
    return dict(data=data, effect=effect)


def diagnostic_table(rows):
    """Routing quality is separate from execution accuracy."""
    body = []
    for r in rows:
        if r["rule"] != "budget" or r["dataset"] != "total":
            continue
        name = "H.21" if r["arm"] == "h21" else label(r["arm"])
        body.append(
            (
                "Saúde" if r["cohort"] == "health" else "Seis conjuntos",
                name,
                (r["selected"], "n"),
                (f"{r['hits']}/{r['targets']}", "n"),
                (f"{100 * float(r['precision']):.1f}%".replace(".", ","), "n"),
                (f"{r['outside_hits']}/{r['outside']}", "n"),
                (r["correct_exposed"], "n"),
                (r["refusals_exposed"], "n"),
            )
        )
    return (
        '<section class="panel"><div class="top"><h3>Detecção de erros compartilhados · fase A</h3>'
        "<p>Mesmas vagas de revisão por população. Um acerto exposto é uma decisão correta da v1 que entraria na fila, inclusive uma recusa correta. Nenhuma resposta foi alterada.</p></div>"
        + table(
            (
                "População",
                "Método",
                ("Vagas", "n"),
                ("Detectados", "n"),
                ("Precisão", "n"),
                ("Fora da H.21", "n"),
                ("Acertos expostos", "n"),
                ("Destes, recusas", "n"),
            ),
            body,
        )
        + "</section>"
    )


def render(
    components,
    effects,
    contrasts,
    runs,
    labels,
    development,
    full,
    definitions,
    scopes,
    diagnostics,
):
    page = Path(__file__).with_name("panel.html").read_text()
    data = aggregates(development, full, definitions, scopes, contrasts, labels)
    data["selection"] = selection_board(contrasts, effects, labels)
    for key, value in data.items():
        literal = json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")
        page = page.replace(f"@@{key}@@", literal.replace('}, "', '},\n"'))
    sections = diagnostic_table(diagnostics) + tables(
        components, effects, contrasts, runs, labels
    )
    if (
        "@@" in page.replace("@@reports@@", "")
        or page.count("@@reports@@") != 1
        or page.count("const capture=null;") != 1
    ):
        raise ValueError("Invalid public panel template")
    return page.replace("@@reports@@", '<div class="reports">' + sections + "</div>")
