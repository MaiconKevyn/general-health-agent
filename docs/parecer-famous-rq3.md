# Segundo parecer simulado para a FAMOUS 2027

**Artigo** · [What Execution Accuracy Hides in Clinical Text-to-SQL, versão 147866b](https://github.com/MaiconKevyn/general-health-agent/tree/147866b6df1ed90c08c950b4fc6bf15a879a5df6/paper) · 20 de dezembro de 2026

**Parecer científico favorável por pequena margem (weak accept).** Confiança moderada. Recomendo a categoria de artigo regular no tema A. **O PDF ainda não está pronto para envio.** Faltam a identificação dos autores e a declaração ética definitiva. Esta avaliação é uma simulação técnica assistida por IA. Não representa decisão do comitê ou validação clínica.

## O que mudou minha recomendação

Na [primeira revisão](parecer-famous-2027.md), faltava saber se a auditoria das perguntas instáveis bastaria para encontrar as divergências observadas. A nova Figura 1 e a seção IV-A respondem diretamente. A conclusão prática é incluir acertos repetidos na amostra de auditoria. O artigo agora entrega um resultado que um avaliador de outro sistema pode usar ao decidir quais previsões inspecionar. A [chamada da FAMOUS](https://sites.google.com/unicz.it/famous-ieeecbms2027/) valoriza justamente interpretações sustentadas e lições aplicáveis.

| Critério | Avaliação da versão atual |
|---|---|
| Originalidade | Moderada e defensável. [SpotIt](https://proceedings.iclr.cc/paper_files/paper/2026/hash/70e692da44c19710386648694e2b899b-Abstract-Conference.html) já procura bases que distingam consultas. [SCARE](https://proceedings.mlr.press/v297/lee26b.html) já avalia correção de SQL e respondibilidade nesses três esquemas. A contribuição específica é cruzar acertos repetidos com intervenções no par original e identificar como o avaliador pode apagar uma edição. |
| Método | O pareamento em D.1 isola a alteração local. A análise retrospectiva está identificada. Os testes de intervenções cobrem apenas R1. Não há base para inferir o que uma nova geração faria após uma mudança nos registros. |
| Resultados | A separação entre 591, 252 e 102 divergências permite avaliar a sensibilidade às regras. A comparação de EX com RS(10) deixa claro por que a preferência pelo plano depende do custo do erro. A comparação com NOCASE limita a alegação de vantagem do validador. |
| Reprodutibilidade | Reproduzi os dois cruzamentos da revisão anterior com uma cópia limpa de [a575eee](https://github.com/MaiconKevyn/general-health-agent/tree/a575eee783b72a4c5eaf8fb4491db917d85188f2), a revisão indicada no texto. Conferi os desfechos derivados. O SQL privado impede a auditoria integral externa de cada previsão. |
| Validade clínica | A discussão evita atribuir toda divergência ao agente. As categorias de causa continuam sendo hipóteses de uma leitura técnica assistida por IA. As conclusões se limitam ao comportamento nos benchmarks. |

## Objeções que eu ainda faria como revisor

### 1. O rendimento de uma auditoria e a cobertura de todos os casos são perguntas diferentes

A partir das contagens publicadas na seção IV-A, o filtro mais restritivo produz o seguinte quadro entre os pares elegíveis de R1.

| Acerto perante o avaliador | Perguntas | Divergências | Frequência dentro do grupo |
|---|---:|---:|---:|
| Nas três rodadas | 1.899 | 102 | 5,37% |
| Em R1, com pelo menos uma falha posterior | 248 | 24 | 9,68% |
| Total | 2.147 | 126 | 5,87% |

No grupo instável, uma proporção maior das consultas divergiu. Ainda assim, inspecionar apenas esse grupo deixaria de fora 102/126 (80,95%) das divergências. Os acertos repetidos constituem 1.899/2.147 (88,45%) dos elegíveis. O resultado justifica incluir os dois grupos. A composição por dificuldade e molde impede inferir um efeito causal da estabilidade. Não há evidência para prescrever uma proporção ótima de amostragem.

**Sugestão para substituir duas frases na seção V-A**

> Among eligible first-run pairs, the strict-filter divergence rate was higher for questions with a later nonmatch (24/248, 9.68%) than for those matched three times (102/1,899, 5.37%). Yet reviewing only the former would miss 102 of 126 divergences because repeated matches were far more common.

### 2. O acerto se repete mesmo quando a consulta muda

A seção III-D define a repetição corretamente. No resumo, eu identificaria o objeto medido já na abertura. Uma formulação possível é *When a system matches a reference answer in three runs, how often does its first query still agree with the reference on modified records?*

Como teste crítico posterior, contei textos de SQL efetivo distintos dentro de cada pergunta, após o processamento do avaliador. O [código que atribui os identificadores](../research/variability_freeze.py) compara texto de SQL localmente a cada pergunta.

| Textos efetivos distintos em três rodadas | Perguntas com três acertos e R1 elegível | Divergências de R1 no filtro mais restritivo |
|---|---:|---:|
| Um | 80 | 0 |
| Dois | 377 | 9 |
| Três | 1.442 | 93 |

Apenas 80/1.899 repetiram o mesmo texto efetivo. Alterações de espaços, aliases ou sintaxe também distinguem textos. A contagem não identifica diferenças estruturais ou semânticas como as investigadas por [SQLStructEval](https://aclanthology.org/2026.findings-aacl.122/). O grupo de 80 é pequeno e selecionado. Zero divergências observadas nesse grupo não demonstra que repetir literalmente uma consulta garante robustez.

### 3. Mostrar um mecanismo que sobreviva ao filtro mais restritivo

O exemplo da temperatura na introdução é claro, mas diferenças restritas a vazio versus nulo ficam fora dos 102 casos em destaque. Verifiquei quais intervenções ainda revelam divergências nesse conjunto. Empates de horário aparecem em 39 casos e remoção de medições em 33. Há sobreposição. Em 26 casos só o cenário de empates revelou divergência sob esse filtro. Em outros 26, só o de medições ausentes. O [construtor dos testes](../research/robust_instances.py) também desloca horários ao criar empates. O cenário localiza uma vulnerabilidade, sem isolar sua causa.

Exemplo sintético para a discussão em uma frase. Se a medição com horário mais recente estiver ausente, escolher o último registro e escolher o último valor não nulo podem devolver respostas diferentes. Esse exemplo ilustra uma possibilidade e não classifica os 33 casos.

As 102 divergências aparecem em 47 das 384 combinações de esquema e família presentes nos 1.899 acertos repetidos. Os números de família são locais ao esquema. Não tratar 1.899 perguntas como observações clínicas independentes. Os intervalos já publicados para ganhos de EX não quantificam a incerteza da proporção de 5,37%. Se for preciso economizar espaço, manter a taxa descritiva, destacar a dependência entre moldes e deixar estes diagnósticos no suplemento.

## Decisão de submissão

- **Resolver antes do envio.** Substituir o cabeçalho de rascunho por autoria e afiliações confirmadas. Registrar a decisão institucional aplicável ou justificar a inaplicabilidade de aprovação formal. Incluir consentimento quando couber. Confirmar termos de uso, envio de contexto ao provedor e declaração de assistência de IA com os autores. A [chamada oficial](https://2027.cbms-conference.org/call-for-papers) explica as exigências de identificação e ética.
- **Revisão científica final.** Priorizar as duas frases sobre frequência e cobertura, distinguir acerto repetido de SQL idêntico no resumo e incluir um exemplo que sobreviva ao filtro. Há espaço para isso condensando a descrição de erros residuais na seção IV-B. Não recomendo acrescentar todas as análises auxiliares ao texto principal.
- **Conferência final.** A versão avaliada compila em seis páginas com 24 referências. Recompilar com os nomes reais e o texto ético, conferir tabelas, paginação e declarar corretamente a trilha. A [página oficial de submissão](https://2027.cbms-conference.org/copia-di-journal-special-issue) indica EasyChair e prazo de 20 de janeiro de 2027 às 23h59 AoE.
- **Encerrar a coleta.** Não condicionaria o aceite a outro modelo, benchmark ou adjudicação clínica para as afirmações computacionais atuais. Uma afirmação de segurança assistencial exigiria evidência adicional.

## Reprodução das verificações deste parecer

Recortes exploratórios deste segundo parecer, externos ao manuscrito avaliado. Executar na raiz com Python 3.12 ou superior. Usam somente desfechos derivados de Luna D.1. A unidade é a pergunta dentro de cada esquema. Nenhuma chamada ao modelo ou consulta aos bancos.

```bash
python3 -m research.variability_tables &&
python3 -m research.robust_tables &&
python3 - <<'PY'
from collections import Counter, defaultdict
from csv import DictReader
from research.robust_tables import STUDY, group_cases
from research.variability_tables import STUDY as RUNS

questions = defaultdict(dict)
with (RUNS / "outcomes.csv").open() as f:
    for row in DictReader(f):
        q = row["dataset"], row["ordinal"]
        assert row["rep"] not in questions[q]
        questions[q][row["rep"]] = row

cases, tests = group_cases((STUDY / "pairs.csv").read_bytes())
sql_count, divergent = Counter(), Counter()
families, affected, scenarios, only = Counter(), Counter(), Counter(), Counter()
unstable = []
for key, case in cases.items():
    if not case["eligible"]:
        continue
    runs = questions[case["dataset"], case["ordinal"]]
    assert set(runs) == {"1", "2", "3"} and runs["1"]["d1"] == "correct_sql"
    strict = {s for s, t in tests[key].items()
              if s != "upper" and t["state"] == "different"
              and t["detail"] not in {"numeric_close", "empty_null"}}
    if any(r["d1"] != "correct_sql" for r in runs.values()):
        unstable.append(bool(strict))
        continue
    ids = {r["effective_id"] for r in runs.values()}
    assert "0" not in ids
    family = (case["dataset"], runs["1"]["family"])
    assert family[1] not in {"", "0"}
    families[family] += 1
    sql_count[len(ids)] += 1
    if strict:
        affected[family] += 1
        divergent[len(ids)] += 1
        scenarios.update(strict)
        if len(strict) == 1:
            only.update(strict)

print("Textos, perguntas, divergências", [(i, sql_count[i], divergent[i]) for i in (1, 2, 3)])
print("Demais elegíveis", len(unstable), sum(unstable))
print("Famílias", len(affected), len(families))
print("Cenários e ocorrências exclusivas", scenarios, only)
assert sql_count == {1: 80, 2: 377, 3: 1442}
assert divergent == {2: 9, 3: 93}
assert (len(unstable), sum(unstable)) == (248, 24)
assert (len(affected), len(families)) == (47, 384)
assert (scenarios["ties"], scenarios["missing"]) == (39, 33)
assert only["ties"] == only["missing"] == 26
PY
```
