"""Generate a local Portuguese case explorer from the public, derived tables."""

import argparse
from html import escape
from pathlib import Path

from .persistence_tables import ROOT, STUDY, build, indexed, rows

DB = {"mimic_iv": "MIMIC-IV", "eicu": "eICU", "mimic_iii": "MIMIC-III"}
LABELS = {
    "agent": "Possível erro do agente",
    "reference": "Possível erro do gabarito",
    "ambiguous": "Ambiguidade",
    "zero_policy": "Ausência e zero",
    "multiplicity": "Repetições",
    "mixed": "Misto",
}
SCENES = {
    "day1": "Datas −1 dia",
    "day30": "Datas −30 dias",
    "day365": "Datas −365 dias",
    "duplicate": "Duplicação",
    "ties": "Empates",
    "missing": "Medidas ausentes",
}
MINI = {
    "1": "também divergiu",
    "0": "elegível, sem divergência comum",
    "": "fora do recorte de quatro",
}
MECHANISMS = {
    "position": (
        "Ordem das medições",
        "O gabarito escolhe horários distintos. Uma posição entre registros pode cair em outro horário ou em outra linha do mesmo horário. Um nulo pode ocupar a posição.",
        "Contam as linhas, os horários distintos ou apenas as medidas válidas? Como desempatar registros simultâneos?",
    ),
    "tied_value": (
        "Valores simultâneos",
        "O horário extremo deixou mais de um valor candidato. Selecionar uma linha esconde alternativas.",
        "É preciso devolver todos os valores, pedir esclarecimento ou aplicar uma regra documentada?",
    ),
    "names": (
        "Mais de um nome no limite temporal",
        "O deslocamento das datas alterou o conjunto de nomes no limite temporal. Os SQLs diferem sobre quais nomes incluir.",
        "Uma resposta singular é exigida? Existe um critério para selecionar um único nome?",
    ),
    "projection": (
        "Amostra ou exame",
        "O gabarito devolve o tipo de amostra. As três consultas devolvem o nome do exame.",
        "Qual das duas informações o enunciado pretende identificar?",
    ),
    "relative": (
        "Janela de dois meses",
        "A referência relaciona os dois eventos no tempo. A alternativa ancora a janela no relógio da pergunta.",
        "O prazo começa em um evento ou é relativo à data da consulta?",
    ),
    "calendar": (
        "Ano anterior ou corte móvel",
        "A referência seleciona o ano civil anterior. As consultas adotam outros limites. Intervalos diferentes podem selecionar as mesmas linhas.",
        "A expressão temporal indica o ano anterior, os últimos doze meses ou um limite de antiguidade?",
    ),
    "event_date": (
        "Data da admissão ou do diagnóstico",
        "Um episódio pode atravessar o corte de ano. Filtrar a admissão seleciona outra população que filtrar a ocorrência do diagnóstico.",
        "O período qualifica a internação ou o registro do diagnóstico?",
    ),
    "simultaneous": (
        "Simultaneidade",
        "Períodos sobrepostos podem começar antes do mês consultado. Exigir início no mês restringe o conjunto.",
        "Basta um intervalo em comum no mês ou é preciso iniciar os dois eventos dentro dele?",
    ),
    "extreme": (
        "Mínimo sem valor medido",
        "A referência ordena em ordem crescente e retorna a data de uma linha cujo valor numérico é nulo. A data existe mesmo sem uma medida que sustente o mínimo.",
        "O contrato permite nulos? Que saída deve representar a ausência de qualquer medida válida?",
    ),
    "sequence": (
        "Sequência de eventos invertida",
        "Na leitura literal, o evento que deveria ocorrer depois ficou do lado anterior da comparação no gabarito. É o indício textual mais direto de inversão.",
        "Um segundo leitor, sem ver a origem das consultas, confirma qual evento precede o outro?",
    ),
    "comparison": (
        "Comparação sem um operando",
        "A referência propaga um nulo e o agente usa um teste de existência que devolve falso quando não há par comparável.",
        "A pergunta exige duas observações presentes? Como distinguir desconhecido de falso?",
    ),
    "episode": (
        "Restrição extra à mesma estadia",
        "A pergunta descreve uma sequência por pessoa. As gerações vinculam os eventos à mesma estadia, excluindo vínculos entre estadias.",
        "A intenção se limita à unidade de atendimento? Também é preciso conferir a fonte de cada evento.",
    ),
    "admission": (
        "Origem da entrada ou tipo de admissão",
        "A redação favorece a origem da entrada. O agente escolhe a categoria administrativa, que pode não indicar a mesma coisa.",
        "O dicionário do banco distingue a origem física da classificação administrativa?",
    ),
    "broad": (
        "Correspondência textual ampla",
        "Uma busca parcial inclui rótulos adicionais. O nome específico favorece um conceito mais estreito.",
        "Os rótulos extras são sinônimos válidos ou representam outros conceitos?",
    ),
    "pairing": (
        "Vínculo entre eventos e internação",
        "As consultas exigem a mesma internação. A referência aceita eventos da mesma pessoa em internações diferentes. Contar pares ou prescrições também pode alterar o ranking.",
        "A relação temporal tem de ocorrer na mesma internação? Que unidade deve entrar na contagem?",
    ),
    "zero": (
        "Total ou saldo sem dados",
        "O gabarito preserva NULL. O agente substitui parcelas ausentes por zero. Um saldo numérico pode esconder a falta de observações.",
        "O registro é completo o suficiente para interpretar ausência como zero? Uma parcela desconhecida invalida o saldo?",
    ),
    "multiplicity": (
        "Mesmo conteúdo repetido",
        "A referência contém várias cópias do mesmo resultado. As três previsões devolvem uma cópia. A comparação integral preserva repetições.",
        "A solicitação pede um valor único, todas as ocorrências ou um resultado por evento?",
    ),
    "unit": (
        "Pessoas, estadias e filtro textual",
        "O gabarito conta estadias para uma pergunta sobre pessoas. O agente amplia o filtro de diagnóstico. Só uma das diferenças explica a saída observada.",
        "Quais termos pertencem à categoria? Como uma pessoa em duas estadias deve ser contabilizada?",
    ),
}
TESTS = {
    "exclude_null": "Filtrar medidas nulas no gabarito reproduziu as três saídas.",
    "no_numeric_extreme": "Sem os nulos, nenhuma medida restou. As gerações devolveram nulo ou nenhuma linha. A forma pode diferir.",
    "rank_alone": "Ordenar registros com desempate por identificador reproduziu as três saídas. Filtrar nulos isoladamente não bastou.",
    "rank_and_null": "Ordenar registros com desempate e excluir nulos reproduziu as três saídas. As duas mudanças isoladas falharam.",
    "rank_records": "Ordenar registros por horário e identificador no gabarito reproduziu as três saídas.",
    "distinct": "Eliminar repetições do resultado do gabarito reproduziu as três saídas.",
    "one_of_many": "Cada geração selecionou um dos valores devolvidos pelo gabarito. Havia ao menos dois valores distintos.",
    "remove_zero": "Remover o valor padrão zero de cada geração reproduziu o gabarito.",
    "absent_operand": "A execução dos operandos mostrou uma ausência. As três gerações responderam falso.",
    "test_column": "Trocar a coluna do gabarito pelo nome do exame reproduziu as três saídas.",
    "term_not_unit": "Trocar estadias por pessoas no gabarito preservou sua saída. Restringir o filtro das três previsões ao termo exato reproduziu o gabarito.",
    "reverse_order": "Inverter apenas o comparador no gabarito reproduziu as três saídas e manteve o resultado no banco original.",
    "same_stay": "Exigir a mesma estadia no gabarito reproduziu as três saídas.",
    "same_admission": "Exigir a mesma internação no gabarito reproduziu as três saídas.",
    "date_of_diagnosis": "Trocar a data de admissão pela de diagnóstico nas três previsões reproduziu o gabarito.",
    "exact_label": "Restringir as três buscas ao rótulo exato reproduziu o gabarito.",
    "arrival_source": "Trocar o campo e o termo de tipo pelos de origem nas três previsões reproduziu o gabarito.",
    "through_cutoff": "Usar o corte de um ano como limite superior no gabarito reproduziu as saídas. As janelas podem diferir em outras bases.",
    "month_entry": "Igualar os inícios não alterou as saídas. Exigir início no mês fez as três retornarem nulo. A referência não retornou linha.",
    "agent_subset": "Cada geração escolheu um subconjunto próprio dos nomes do gabarito.",
    "mixed_subset": "Duas gerações incluíram o nome do gabarito e outro nome. A terceira escolheu apenas a alternativa.",
    "clock_window": "Reancorar a janela no relógio da pergunta reproduziu as três saídas.",
}


def card(case, tests, positions):
    db, i = case["dataset"], case["ordinal"]
    cat = case["category"]
    title, reason, decide = MECHANISMS[case["mechanism"]]
    items = []
    for s in case["scenarios"].split():
        t = tests[db, i, s]
        sides = [
            name
            for key, name in (
                ("ref", "gabarito"),
                ("r1", "R1"),
                ("r2", "R2"),
                ("r3", "R3"),
            )
            if t[key + "_changed"] == "1"
        ]
        equal = (
            "R1–R3 concordaram entre si."
            if t["same_predictions"] == "1"
            else "R1–R3 também divergiram entre si."
        )
        extra = ""
        if (db, i, s) in positions:
            a = positions[db, i, s]
            extra = f" Só desempatar, mantendo horários distintos, reproduziu {a['tie']}/3 saídas. Ordenar registros reproduziu {a['rank']}/3."
            if a["filtered"]:
                extra += f" Sem nulos, os resultados foram {a['filtered']}/3 sem outra mudança, {a['filtered_tie']}/3 com desempate e {a['filtered_rank']}/3 por registro."
        items.append(
            f"<li><strong>{SCENES[s]}</strong> · Mudança frente ao original em {', '.join(sides)}. {equal}<br>{TESTS[t['probe']]}{extra}</li>"
        )
    mini = MINI[case["mini_common"]]
    keep = (
        "Persiste sem ausências e empates"
        if case["retained"] == "1"
        else "Depende de ausências ou empates"
    )
    return f"""<details data-cat="{cat}" data-db="{db}" data-kept="{case["retained"]}" data-mini="{case["mini_common"]}" data-scenes="{case["scenarios"]}">
    <summary><span>{DB[db]} · {i}</span><b>{title}</b><em>{LABELS[cat]}</em></summary>
    <article><p>{reason}</p><ul>{"".join(items)}</ul>
    <p><strong>Para decidir</strong> · {decide}</p>
    <small>{case["distinct_texts"]} textos SQL distintos · {keep} · Mini {mini}</small></article></details>"""


def select(field, title, labels):
    options = "".join(
        f'<option value="{key}">{escape(label)}</option>'
        for key, label in labels.items()
    )
    return f'<select aria-label="{title}" data-filter="{field}"><option value="">{title}</option>{options}</select>'


def render():
    data = build()
    for name, value in data.items():
        if value != (STUDY / name).read_bytes():
            raise ValueError("Table mismatch")
    tests, positions = [
        indexed((STUDY / (k + ".csv")).read_bytes(), ["dataset", "ordinal", "scenario"])
        for k in ("probes", "positions")
    ]
    cards = "".join(card(c, tests, positions) for c in rows(data["cases.csv"]))
    menus = "".join(
        [
            select("cat", "Todas as hipóteses", LABELS),
            select("db", "Três bancos", DB),
            select("scenes", "Todos os cenários", SCENES),
            select(
                "kept",
                "Todos os recortes",
                {"1": "Sem ausências e empates", "0": "Apenas ausências ou empates"},
            ),
            select(
                "mini",
                "Todos os casos Mini",
                {
                    "1": "Divergiu nas quatro",
                    "0": "Sem cenário comum nas quatro",
                    "na": "Mini fora do recorte",
                },
            ),
        ]
    )
    return PAGE.replace("MENU", menus).replace("CARDS", cards)


PAGE = """<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>RQ3 · 93 divergências persistentes</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f6;color:#152b3b;font:16px/1.52 system-ui,sans-serif}
main{margin:auto;max-width:1060px;padding:4vw 20px}h1{font-size:clamp(26px,4vw,43px);line-height:1.15;margin:10px 0 18px}
small,span,em{font-size:14px;color:#365366}em{font-style:normal;color:#00675e}header p{max-width:86ch}
nav{display:flex;flex-wrap:wrap;gap:7px;margin:24px 0 8px}select,input,button{min-width:0;padding:9px;border:1px solid #c7d4db;border-radius:7px;background:white;color:inherit;font:inherit;font-size:14px}
button{cursor:pointer;background:#164e57;color:white}#count{display:block;margin:15px 0;font-weight:600}
details{background:#fff;border:1px solid #dbe4e8;border-radius:8px;margin:6px 0}
summary{cursor:pointer;display:grid;grid-template-columns:18px 160px 1fr 213px;align-items:center;gap:8px;padding:15px}summary::before{content:'+'}details[open] summary::before{content:'−'}
summary::-webkit-details-marker{display:none}article{padding:0 30px 22px;max-width:96ch}li{margin-bottom:12px}details[open]{border-color:#137a78}details[open] summary{background:#e8f5f2}
@media(max-width:760px){summary{grid-template-columns:16px 1fr}summary b,em{grid-column:2}article{padding:0 16px 12px}}
@media print{nav{display:none}details{break-inside:avoid}}
</style><main><header><small>GENERAL HEALTH AGENT &nbsp; / &nbsp; RQ3 &nbsp; / &nbsp; REVISÃO TÉCNICA</small>
<h1>93 divergências persistentes</h1>
<p>As três gerações concordaram com o gabarito no banco original e divergiram dele em pelo menos uma mesma cópia modificada. São 118 combinações de pergunta e cenário. Abra uma ficha para ver o que mudou, o teste feito e a decisão pendente.</p>
<p><b>Leitura provisória.</b> Os testes foram escolhidos após a inspeção. Reproduzir a saída oposta em uma cópia não prova a intenção da pergunta. O número da ficha é a posição na partição. Preserve o cegamento dos revisores clínicos.</p></header>
<nav>MENU<input type="search" aria-label="Pesquisar" placeholder="Buscar tema ou número"><button id="reset">Limpar</button><button id="openAll">Expandir fichas</button></nav>
<output id="count" aria-live="polite">93 de 93 perguntas</output>CARDS</main>
<script>
const all=[...document.querySelectorAll('details')], menus=[...document.querySelectorAll('select')], search=document.querySelector('input');
const norm=t=>t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
function apply(){
let n=0;
for(const d of all){
d.hidden=!menus.every(m=>!m.value||(d.dataset[m.dataset.filter]||'na').split(' ').includes(m.value))||!norm(d.textContent).includes(norm(search.value));
if(!d.hidden)n++;
}
document.querySelector('#count').textContent=n+' de 93 perguntas';
}
document.querySelector('nav').oninput=apply;
document.querySelector('#reset').onclick=()=>{for(let m of menus)m.value='';search.value='';apply()};
document.querySelector('#openAll').onclick=e=>{const expand=all.some(d=>!d.hidden&&!d.open);for(let d of all)if(!d.hidden)d.open=expand;e.target.textContent=expand?'Recolher fichas':'Expandir fichas'};
</script></html>"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    path = parser.parse_args().out.resolve()
    if not path.is_relative_to((ROOT / "runs").resolve()):
        parser.error("Use runs/")
    html = render()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as f:
        f.write(html)
