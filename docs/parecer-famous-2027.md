# Parecer simulado para a FAMOUS do IEEE CBMS 2027

**What Execution Accuracy Hides in Clinical Text-to-SQL** · [Versão avaliada, ecb4146](https://github.com/MaiconKevyn/general-health-agent/blob/ecb4146ca762624c853179fa0cf6510823254060/paper/main.tex) · 20 de dezembro de 2026

Revisão técnica assistida por IA, sem vínculo com o comitê e sem adjudicação clínica. O parecer examina a versão de seis páginas, seis tabelas e duas figuras. As verificações exploratórias abaixo usam apenas desfechos derivados. Essas análises ficaram fora dos protocolos congelados. A [revisão posterior](../paper/main.tex) incorporou os cruzamentos como análises exploratórias. O parecer abaixo se refere exclusivamente à versão avaliada em `ecb4146`.

## Recomendação ao comitê

**Rejeição por pequena margem na versão atual (weak reject), com confiança moderada.** Eu reconsideraria após uma revisão substancial da argumentação com as medições já disponíveis. A adequação ao [tema A da FAMOUS](https://sites.google.com/unicz.it/famous-ieeecbms2027/) é alta. O risco científico principal é apresentar três análises interessantes em paralelo sem mostrar o que uma revela sobre os limites da outra. O risco administrativo imediato é submeter o rascunho com identificação e declaração ética incompletas.

A pergunta que eu levaria à discussão do comitê é simples. **Se um sistema acertou uma pergunta em todas as rodadas, ainda vale testar as consultas em outros registros?** Há evidência direta nos arquivos do estudo para responder a essa pergunta. Eu faria dela o fio condutor da conclusão.

| Critério | Parecer | Fundamentação |
|---|---|---|
| Adequação à trilha | Forte | Há resultados negativos, comparação com controle simples e diagnóstico do mecanismo de normalização. |
| Originalidade | Moderada | A contribuição mais defensável é mostrar como três verificações se complementam em EHR. Falta confrontar os trabalhos mais próximos. |
| Desenho | Bom para exploração | O pareamento C.3/D.1 é convincente. Comparações entre prompts e entre modelos têm fontes adicionais de variação. |
| Evidência | Forte para concordância com referências | Atribuir erros clínicos ao gerador exigiria outro padrão de referência. Algumas diferenças são sensíveis à intervenção escolhida. |
| Reprodutibilidade | Boa para conferir estatísticas | Os derivados permitem verificar tabelas. O leitor externo não consegue inspecionar as previsões privadas nem repetir integralmente a execução original. |
| Comunicação | Boa, com excesso de objetivos | O título funciona. O resumo dedica espaço às ablações e deixa em segundo plano a contribuição mais relevante para a trilha. |

## Originalidade e trabalhos que um revisor pode citar

A busca foi dirigida aos trabalhos próximos, sem pretensão de revisão sistemática ou prioridade histórica.

- [Zhong, Yu e Klein, EMNLP 2020](https://aclanthology.org/2020.emnlp-main.29/) já comparam pares de consultas em múltiplas instâncias e aparecem no artigo. [SpotIt, ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/70e692da44c19710386648694e2b899b-Abstract-Conference.html) busca instâncias que distingam consultas por verificação formal limitada. A novidade aqui está na auditoria de registros clínicos modificados, combinada à repetição da geração e à inspeção do avaliador. O conjunto de oito intervenções não oferece garantia de equivalência.
- [SCARE](https://proceedings.mlr.press/v297/lee26b.html) já avalia respondibilidade e correção de SQL justamente em MIMIC-III, MIMIC-IV e eICU. É a omissão mais importante em trabalhos relacionados. D.1 só pode substituir a grafia de literais após a geração. Uma comparação de escores com SCARE seria inadequada, pois mudam as entradas e o objetivo.
- [SQLStructEval](https://aclanthology.org/2026.findings-aacl.122/) estuda variação estrutural entre consultas que acertam. Aqui medimos mudança no estado de acerto e divergência entre resultados com SQL fixo. O contraste ajuda a explicar por que consultas textualmente distintas, instabilidade de acerto e divergência semântica são conceitos diferentes.
- A [auditoria de anotações em BIRD Mini-Dev e Spider 2.0-Snow](https://arxiv.org/abs/2601.08778) reforça a cautela com o gabarito. O estudo presente usa Spider 1.0. Não transportar taxas de erro de outras versões nem descontar acertos do placar original.

**Sugestão para a introdução, em inglês**

> We ask whether repeated execution matches on a fixed EHR database predict agreement when its records change. We pair this analysis with a check of which SQL edits survive benchmark normalization. Together, these tests separate generation instability, scorer sensitivity and dependence on the observed records.

Essa formulação só deve entrar se o cruzamento retrospectivo abaixo for incorporado e identificado como tal.

## Questões maiores

### 1. A RQ3 pode demonstrar a contribuição central com as mesmas perguntas

A Tabela VI apresenta 467 trocas entre 3.333 respondíveis e 703 divergências entre 2.147 pares elegíveis. Os denominadores diferem. O leitor não consegue deduzir quanto a estabilidade em três rodadas protege contra divergências. Nunca somar as duas contagens nem assumir independência.

**Análise exploratória posterior a esta versão.** Cruzei os resultados por esquema e ordinal. Para cada acerto elegível da primeira rodada de Luna D.1, verifiquei se a mesma pergunta também acertou em R2 e R3. Só o par de consultas de R1 foi testado nas cópias modificadas. Cada pergunta conta uma vez por coluna.

| Esquema | Pares elegíveis R1 | Também acertaram R2 e R3 | Entre estes, divergiram em algum cenário | Sem maiúsculas | Recorte mais restritivo |
|---|---:|---:|---:|---:|---:|
| MIMIC-IV | 700 | 638 | 219 | 95 | 39 |
| eICU | 709 | 614 | 212 | 80 | 30 |
| MIMIC-III | 738 | 647 | 160 | 77 | 33 |
| Total | 2.147 | 1.899 | 591 | 252 | 102 |

Entre os 1.899 acertos repetidos elegíveis, **591 (31,12%)** divergiram em ao menos uma intervenção, **252 (13,27%)** sem a capitalização e **102 (5,37%)** após excluir também diferenças restritas a vazio versus nulo ou diferenças numéricas escalares de até 10⁻⁶. Cada coluna restringe o conjunto da coluna anterior. Entre os 248 restantes, as contagens correspondentes são 112, 35 e 24. Os grupos diferem em composição e dificuldade. Não cabe uma inferência causal de proteção.

Aqui, estabilidade significa acertar nas três rodadas, ainda que o SQL gerado seja diferente. As perguntas compartilham moldes. A comparação é descritiva, condicionada à elegibilidade em R1 e a estas três gerações. O contraste não testa o que aconteceria se o agente consultasse novamente as cópias alteradas. [Reprodução dos recortes](#como-conferir-os-recortes).

### 2. O número de divergências depende fortemente da intervenção

Das 543 divergências sob capitalização, 399 ocorreram quando só o resultado da referência mudou. A mudança de grafia pode invalidar uma hipótese da própria consulta de referência. Os 703/2.147 são evidência de comportamento distinto nos cenários testados. Interpretar 32,74% como taxa de erro clínico seria incorreto. O texto já reconhece a limitação, mas o resumo dá pouco espaço à magnitude da sensibilidade.

- Colocar 703, 287 e 126 lado a lado com denominador 2.147 e identificar os dois recortes posteriores. Os 126 também não são erros adjudicados. Uma linha nula e nenhuma linha podem ter significados diferentes.
- Para o subconjunto booleano, reportar **82/350 com todas as intervenções e 12/350 sem capitalização**, conforme a [análise congelada](robustez-semantica.md). Os 13 de [sensitivity.csv](../experiments/2026-12-20-robustness/sensitivity.csv) incluem resultados escalares fora do subconjunto booleano. São populações diferentes.
- Mostrar um mecanismo concreto. Em [211 dos 222 casos](robustez-semantica.md) com discrepância entre vazio e nulo, a referência usava ordenação e limite e a previsão usava mínimo ou máximo. Em um exemplo sintético com conjunto vazio, `ORDER BY valor DESC LIMIT 1` pode retornar zero linhas e `MAX(valor)` pode retornar uma linha nula. A associação observada não identifica a causa em cada caso.
- Dar visibilidade à exposição. O teste de mudança de passagem alterou resultados em só seis perguntas. Zero divergências nesse cenário oferece pouca evidência de robustez. [Contagens por intervenção](../experiments/2026-12-20-robustness/scenarios.csv).

### 3. O efeito medido na RQ1 depende do objetivo

O fatorial é limitado a B.1, C.1, C.2 e C.3. Em MIMIC-IV a interação observada foi de +2,90 p.p. Os prompts receberam gerações distintas e uma única ordem dos componentes foi avaliada. Evitar atribuir esse ganho a uma interação estável do modelo. B.2 altera as instruções, a estrutura de saída e a validação. O contraste mede o efeito observado de exigir um plano explícito nesse formato.

Os **74 casos extras de recusa em respondíveis** são saldo líquido. No cruzamento posterior de B.1 com B.2, 95 perguntas respondíveis passaram de tentativa para recusa. Dessas, 39 antes acertavam e 56 já falhavam. Outras 21 foram de recusa para tentativa, com três acertos. Assim, seria incorreto escrever que o plano destruiu 74 respostas corretas. Os 82 acertos adicionais em irrespondíveis usam outro denominador.

Há ainda uma inversão de preferência. A EX caiu nos três esquemas, mas o [escore de confiabilidade da tarefa EHRSQL 2024](https://aclanthology.org/2024.clinicalnlp-1.62/) com penalidade 10 melhorou em MIMIC-IV de −265,09 para −256,58. A [mesma fórmula aplicada pelo projeto](../experiments/2026-12-19-transfer/metrics.csv) também favorece B.2 nos testes externos. Atribui um ponto por acerto ou recusa correta, zero por recusa indevida e −10 por erro de tentativa, em escala de 100 sobre todas as perguntas. A penalidade é uma convenção do benchmark. Não há fundamento clínico para escolher esse custo no hospital. Mostrar a inversão em uma frase evita concluir que planejamento é intrinsecamente prejudicial. [Métricas de desenvolvimento](../experiments/2026-12-19-d1/metrics.csv).

### 4. A RQ2 reúne três comparações com interpretações diferentes

1. **Transferência de prompts.** O contraste C.3 contra A ganhou 12,87 e 14,52 p.p. em eICU e MIMIC-III. Nas perguntas sem coincidência textual de molde, os ganhos ficaram em 4,42 e 6,57 p.p. Destacar esse recorte já medido. A mesma família de benchmarks e dados embaralhados limita alegações de transferência entre hospitais. [Pares por grupo](../experiments/2026-12-19-transfer/paired.csv).
2. **Efeito de D.1 na mesma geração.** Em MIMIC-IV o bruto repetido já tinha 668 acertos, contra 657 na geração original. A validação levou 668 a 722. O ganho observado não demonstra vantagem do teste de unicidade sobre `NOCASE`. Distinguir também normalização externa de recuperação de valores. A regra que põe todo o SQL em minúsculas apaga mecanicamente as edições. Preservar a caixa somente na previsão reduz o desempenho do controle C.3 e deixa D.1 igual. Essa análise assimétrica é um diagnóstico do avaliador. [Reexecução](reaplicacao-d1.md).
3. **Replicação com outro gerador.** A comparação absoluta usa Luna R1 e Mini em uma rodada. O contraste dos ganhos usa a média de três rodadas de Luna e uma de Mini. O mini não repetiu a série completa de ablações nem os testes contrafactuais. O estudo cobre dois modelos do mesmo provedor. A Figura 2 deve continuar apresentando os intervalos como condicionais às gerações coletadas. Para comparar efeitos, usar o [intervalo direto da diferença](../experiments/2026-12-20-mini/intervals.csv), sem inferir diferença pela sobreposição das barras.

### 5. A atribuição de causas é a parte menos auditável

A seção clínica enumera 13, 10, oito e um casos por causa principal dos 32 falsos negativos. A classificação foi técnica, assistida por IA, sem parecer clínico independente. Informar o responsável e a regra de categorização no método, perto do resultado. [Protocolo](../experiments/2026-12-19-semantic/protocol.md) e [anotações](../experiments/2026-12-19-semantic/review.tsv).

Separar a direção do erro de sua frequência condicional. Há 32/349 discordâncias nas referências positivas e 8/41 nas negativas com previsão binária. As 27 saídas sem previsão binária ficam fora dessas razões. Não comparar os riscos clínicos de falsos negativos e positivos por contagem bruta. Sem especialistas disponíveis, conservar a [revisão cega](../experiments/2026-12-20-clinical-review/protocol.md) como trabalho futuro. O estudo de concordância computacional é publicável em princípio sem adjudicação, desde que seu escopo permaneça explícito.

## O que mudaria nas seis páginas

| Prioridade | Local | Ação antes de submeter |
|---|---|---|
| Impeditiva | Primeira página e ética | Inserir autores e afiliações confirmados. Documentar decisão institucional ou fundamento de inaplicabilidade, consentimento quando cabível, termos de uso e envio de perguntas, esquema e candidatos ao provedor. Conferir declaração de assistência de IA. |
| Alta | Resumo e introdução | Manter o título. Abrir com a possibilidade de acertos repetidos ainda divergirem sob intervenções. Usar uma frase com numerador e denominador, identificando o recorte posterior. Reduzir a enumeração de variantes. |
| Alta | Trabalhos relacionados | Confrontar SCARE e SpotIt diretamente. Remover detalhes de sistemas distantes para liberar espaço. |
| Alta | Métodos e resultados | Declarar quais expectativas precederam a coleta, distinguir mudanças de prompt de validação no mesmo SQL e explicar os critérios de classificação dos erros. Apresentar a troca de preferência em RS(10). |
| Alta | Tabela VI e discussão | Conservar os denominadores de cada teste e acrescentar a interseção entre estabilidade e divergência. Usar o exemplo vazio/nulo e mostrar a sensibilidade das inversões booleanas. |
| Média | Tabelas II e IV | Compactar a matriz de componentes ou transferir detalhes ao suplemento. Dar prioridade aos contrastes clínicos, preservando os resultados gerais como verificação de escopo. Distinguir os ganhos entre modelos dos ganhos dentro da geração. |
| Média | Reprodutibilidade | Apontar para uma revisão fixa do repositório. Incluir um exemplo sintético reproduzível de normalização. Distinguir conferência dos CSVs, reexecução de SQL privado e novas gerações. |

A [chamada do CBMS 2027](https://2027.cbms-conference.org/call-for-papers) prevê avaliação simples-cega e exige uma discussão ética. A [versão Demo do MIMIC-IV](https://physionet.org/content/mimic-iv-demo/2.2/) é de acesso aberto. Essa informação sozinha não resolve as obrigações institucionais do estudo, as condições dos demais conjuntos ou o tratamento dos dados pelo provedor. O parecer não presume dispensa ética nem acesso a prontuários reais de hospitais parceiros.

**Decisão de escopo.** Encerrar a coleta para este artigo. Não vejo necessidade de outro modelo, nova variante ou outro benchmark para responder às três perguntas no escopo declarado. Eu mudaria meu parecer para favorável se a contribuição frente aos trabalhos próximos, a fragilidade dos acertos repetidos e os limites das intervenções estivessem claros, com as pendências formais resolvidas. Isso é um julgamento de revisão simulada, sem estimativa de probabilidade de aceitação.

## Como conferir os recortes

Execute na raiz do repositório com Python 3.12 ou superior. Os verificadores validam os artefatos anteriores. O bloco cruza apenas identificadores internos e estados categóricos. Não precisa de API, bases ou previsões. Não altera as métricas. A análise surgiu durante o parecer, depois de conhecidos os resultados. O artigo revisado identifica essa análise como exploratória.

```bash
python3 -m research.tables --study experiments/2026-12-19-c3 &&
python3 -m research.transfer_tables &&
python3 -m research.variability_tables &&
python3 -m research.robust_tables &&
python3 - <<'PY'
from collections import Counter, defaultdict
from csv import DictReader
from pathlib import Path
from research.robust_tables import STUDY, group_cases

def read(study):
    path = Path("experiments") / ("2026-12-" + study) / "outcomes.csv"
    with path.open() as stream:
        yield from DictReader(stream)

runs = defaultdict(dict)
for r in read("20-variability"):
    key = r["dataset"], r["ordinal"]
    assert r["rep"] not in runs[key]
    runs[key][r["rep"]] = r["d1"]
cases, tests = group_cases((STUDY / "pairs.csv").read_bytes())
first = {k for k, run in runs.items() if run["1"] == "correct_sql"}
assert first == {(r["dataset"], r["ordinal"]) for r in cases.values()}
assert len(first) == len(cases) == 2169
counts = defaultdict(Counter)
flips = [set(), set()]
for case, r in cases.items():
    if not r["eligible"]:
        continue
    run = runs[r["dataset"], r["ordinal"]]
    assert set(run) == {"1", "2", "3"}
    stable = all(status == "correct_sql" for status in run.values())
    diff = {s: t["detail"] for s, t in tests[case].items() if t["state"] == "different"}
    other = {v for s, v in diff.items() if s != "upper"}
    strict = other - {"empty_null", "numeric_close"}
    if "boolean_hit" in r["strata"].split():
        for target, details in zip(flips, (diff.values(), other)):
            if any(v.startswith("flip") for v in details):
                target.add(case)
    for db in (r["dataset"], "total"):
        counts[db]["eligible"] += 1
        counts[db]["stable"] += stable
        for label, subset in (("any", diff), ("without_upper", other), ("strict", strict)):
            counts[db][label] += bool(subset)
            counts[db]["stable_" + label] += stable and bool(subset)

for db, values in counts.items():
    print(db, dict(values))
assert [len(g) for g in flips] == [82, 12]
assert counts["total"] == dict(eligible=2147, stable=1899, any=703,
    without_upper=287, strict=126, stable_any=591, stable_without_upper=252,
    stable_strict=102)

before, after = {}, {}
for study in ("19-c3", "19-transfer"):
    for r in read(study):
        if r["dataset"] not in {"ehrsql", "eicu", "mimic_iii"}:
            continue
        if r["answerable"] == "1" and r["variant"] in ("b1", "b2"):
            group = before if r["variant"] == "b1" else after
            key = r["dataset"], r["ordinal"]
            assert key not in group
            group[key] = r["status"]
assert before.keys() == after.keys() and len(before) == 3333
new = Counter(before[k] for k in before if after[k] == "missed" != before[k])
back = Counter(after[k] for k in before if before[k] == "missed" != after[k])
print("Novas recusas", new, "Novas tentativas", back)
assert (new.total(), new["correct_sql"], back.total(), back["correct_sql"]) == (95, 39, 21, 3)
PY
```
