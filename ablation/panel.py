"""Render docs/painel-agente.html from the same tables the paper uses."""

from collections import defaultdict
from html import escape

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
)
SCOPES = dict(sample="100 perguntas fixas por conjunto", full="população integral")
STYLE = """
:root{color-scheme:light dark;--ink:#1d2733;--dim:#5d6b7a;--line:#d9e0e7;--card:#fff;
--page:#f4f6f8;--up:#0b6e4f;--down:#a83232}
@media(prefers-color-scheme:dark){:root{--ink:#e6ebf0;--dim:#9aa8b6;--line:#2d3742;
--card:#1a2129;--page:#12171d;--up:#5fd0a5;--down:#f09a9a}}
*{box-sizing:border-box}
body{margin:0;padding:32px 20px;background:var(--page);color:var(--ink);
font:16px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:auto;display:grid;gap:24px}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px}
h1,h2{margin:0 0 8px;line-height:1.2}h1{font-size:28px}h2{font-size:19px}
p{margin:0 0 12px;color:var(--dim);max-width:75ch}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:8px 10px;border-top:1px solid var(--line);text-align:left;vertical-align:top}
th{color:var(--dim);font-weight:600;border-top:0}
.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.up{color:var(--up)}.down{color:var(--down)}a{color:inherit}
"""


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
    return '<div class="scroll"><table>\n' + "\n".join(lines) + "\n</table></div>"


def signed(value, digits=1):
    return number(value, digits), f"n {tone(value)}".strip()


def render(components, effects, contrasts, runs, labels):
    parts = [
        "<section><h1>General Health Agent</h1><p>O que o agente aprende do próprio "
        "banco, o que só a documentação resolve e quais componentes ainda ajudam. "
        "Objetivo, estado e próxima decisão em <a href='projeto.md'>projeto.md</a>."
        "</p></section>",
        "<section><h2>Componentes</h2><p>Cada um é um campo da configuração. Fica se "
        "o intervalo do ganho médio em saúde estiver acima de zero e as recusas "
        "corretas não caírem mais de 1 ponto, na população integral.</p>"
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
        rows = [r for r in effects if r["run"] == name]
        body = table(
            (
                "Pergunta",
                "Contraste",
                ("EX, pontos", "n"),
                ("IC 95%", "n"),
                ("Recusas", "n"),
            ),
            [
                (
                    r["rq"],
                    f"{label(r['intervention'])} − {label(r['control'])}",
                    signed(r["delta_pp"]),
                    (f"{number(r['low'])} a {number(r['high'])}", "n"),
                    signed(r["refusal_pp"]),
                )
                for r in rows
            ],
        )
        grid = defaultdict(dict)
        for r in contrasts:
            if r["run"] == name and r["family"] != "exploratory":
                grid[r["intervention"], r["control"]][r["dataset"]] = r
        cells = table(
            ("Contraste", *((v, "n") for v in labels.values())),
            [
                (
                    f"{label(a)} − {label(b)}",
                    *(
                        signed(found[d]["delta_pp"]) if d in found else ("—", "n")
                        for d in labels
                    ),
                )
                for (a, b), found in grid.items()
            ],
        )
        parts.append(
            f"<section><h2>Coleta {escape(name)}</h2><p>{escape(run['date'])} · "
            f"{escape(run['model'])} · {SCOPES[run['scope']]}. Média dos conjuntos de "
            "saúde com peso igual e reamostragem por família de perguntas.</p>"
            f"{body}</section><section><h2>Diferença de EX por conjunto · "
            f"{escape(name)}</h2>{cells}</section>"
        )
    return (
        '<!DOCTYPE html>\n<html lang="pt-BR"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>Painel do agente</title><style>{STYLE}</style></head><body><main>\n"
        + "\n".join(parts)
        + "\n</main></body></html>\n"
    )
