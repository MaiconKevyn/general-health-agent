"""Write a private, offline review of changed D.1 queries and their paired scores."""

import argparse
from collections import Counter
from .tables import csv_bytes
from pathlib import Path
from html import escape

from healthbench.datasets import load
from healthbench.report import load_report
from healthbench.run import read
from .d1_tables import DESIGN, ROOT, SIZES

PAGE = """<!doctype html><html lang="pt-BR"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>D.1 · Revisão local</title>
<style>
body{font:16px/1.5 system-ui;color:#132b35;background:#f5f7f7;max-width:1120px;padding:2.4vw;margin:auto}
small{color:#46646c}h1{line-height:1.16}select{font:inherit;border:1px solid #bac9cc;border-radius:6px;margin:4px;padding:6px}
details{border-top:1px solid #b4c8ca;padding:14px 2px}summary{cursor:pointer;font-weight:550}
section{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,350px),1fr));gap:12px}
pre{background:white;padding:14px;border-radius:8px;white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.55 monospace}
mark{padding:3px 8px;border-radius:5px;background:#dce6e9}[data-state="Ganho"] mark{background:#b6efdb}[data-state="Perda"] mark{background:#ffcbc4}
</style>
<small>HEALTHBENCH · REVISÃO LOCAL · USO RESTRITO</small>
<h1>O que mudou com a validação de valores?</h1>
<p>Somente consultas alteradas. C.3r e D.1 usam a mesma resposta. O gabarito entra apenas na avaliação.</p>
<select aria-label="Conjunto" id="dataset"><option value="">Todos os conjuntos</option><option>Spider</option><option>BIRD</option><option>EHRSQL</option></select>
<select aria-label="Transição" id="state"><option value="">Todas as transições</option><option>Ganho</option><option>Perda</option><option>Acerto mantido</option><option>Erro mantido</option></select>
<p id="total" aria-live="polite"></p>"""
SCRIPT = """<script>
function filterCases(){
 const dataset=document.getElementById('dataset').value,state=document.getElementById('state').value;
 let n=0;
 for(const el of document.querySelectorAll('details')){
 el.hidden=!!((dataset && el.dataset.db!==dataset)||(state && el.dataset.state!==state));
 if(!el.hidden)n++;
 }
 document.getElementById('total').textContent=n+' consultas';
}
document.querySelectorAll('select').forEach(el=>el.onchange=filterCases);filterCases();
</script></html>"""


def render(runs):
    folder = runs / DESIGN["d1"]
    _, raw = load_report(runs / DESIGN["c3r"])
    _, final = load_report(folder)
    parts = [PAGE]
    groups = Counter()
    for case, a, b in zip((c for d in SIZES for c in load(d)), raw, final, strict=True):
        if case.key != a["key"] or case.key != b["key"]:
            raise ValueError("Misaligned cases")
        if a["sql"] == b["sql"]:
            continue
        record = read(folder / "predictions" / (case.key + ".json"))
        if record["raw_sql"] != a["sql"]:
            raise ValueError("Different original SQL")
        changed = [
            f"{x['table']}.{x['column']}"
            for x in record["grounding"]["checks"]
            if x["decision"] == "replaced"
        ]
        state = {
            ("True", "True"): "Acerto mantido",
            ("True", "False"): "Perda",
            ("False", "True"): "Ganho",
            ("False", "False"): "Erro mantido",
        }[a["correct"], b["correct"]]
        groups[case.dataset, ", ".join(sorted(set(changed))), state] += 1
        label = {"spider": "Spider", "bird": "BIRD", "ehrsql": "EHRSQL"}[case.dataset]
        parts.append(
            f'<details data-db="{label}" data-state="{state}"><summary><mark>{state}</mark> {label} · {escape(case.db.stem)} · {escape(case.question)}</summary>'
        )
        parts.append(f"<p>{escape(', '.join(changed))}</p><section>")
        for name, row in (("C.3r", a), ("D.1", b)):
            parts.append(
                f"<div><b>{name} · {escape(row['status'])}</b><pre>{escape(row['sql'])}</pre></div>"
            )
        parts.append(
            f"</section><b>Referência</b><pre>{escape(case.gold or 'Abstenção')}</pre></details>"
        )
    rows = [
        dict(
            dataset=d,
            fields=f,
            gained=groups[d, f, "Ganho"],
            lost=groups[d, f, "Perda"],
            kept_correct=groups[d, f, "Acerto mantido"],
            kept_wrong=groups[d, f, "Erro mantido"],
        )
        for d, f in sorted({(d, f) for d, f, state in groups})
    ]
    if rows:
        (folder / "fields.csv").write_bytes(csv_bytes(rows))
    (folder / "report.html").write_text("".join(parts) + SCRIPT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=Path, default=ROOT / "runs")
    render(parser.parse_args().runs)
