# Auditoria semântica de D.1 em três esquemas clínicos

[Interpretação e limites](../../docs/revisao-semantica.md) · [Protocolo inicial](protocol.md) · [Diagnósticos retrospectivos](followup.md) · [Versão do artigo](../../paper/history/2026-12-19-semantic.tex)

A unidade é a pergunta. A análise reutiliza as saídas de [D.1 em desenvolvimento](../2026-12-19-d1/README.md) e do [estudo externo](../2026-12-19-d1-transfer/README.md) sob os avaliadores principais. Trata-se de uma revisão exploratória posterior ao congelamento de EX. Os arquivos SHA-256 documentam os insumos e a sequência local de decisões. Não houve pré-registro externo, ajuste do agente ou nova geração.

## Verificação sem banco de dados ou chave de API

Execute na raiz do repositório. O primeiro comando usa apenas a biblioteca padrão. Ele confere o manifesto e reconstitui as quatro tabelas a partir dos desfechos e anotações. Os testes exigem o ambiente Python de D.1. Eles conferem a Tabela VIII, as definições e a cópia temporal em um SQLite artificial.

```bash
study=experiments/2026-12-19-semantic
python3 -m research.semantic_tables
shasum -a 256 -c "$study"/{preflight,probes,followup,supplements}.sha256
.venv/bin/python -m pytest -q tests/test_semantic.py
```

| Arquivo | Uso |
|---|---|
| [cases.csv](cases.csv) | Uma linha por pergunta. `v` indica MIMIC-IV, `e` eICU e `m` MIMIC-III. O sufixo é o ordinal local a partir de 1, sem identificador de paciente. |
| [coverage.csv](coverage.csv) | Cobertura do replay, falhas, recusas, tentativas, vazio e nulo. |
| [boolean.csv](boolean.csv) | Matriz de confusão. `all` já inclui `existence`. Usar TP + FN e TN + FP para os denominadores binários. `positive` inclui também as referências positivas sem previsão binária. |
| [probes.csv](probes.csv) | Perguntas com testes nas duas cópias. `neg_to_pos` indica referência negativa e previsão positiva dentro da cópia. |
| [review.tsv](review.tsv) e [mechanisms.csv](mechanisms.csv) | Anotações técnicas de 40 erros de polaridade, 36 divergências temporais e 11 contraexemplos. A perda `v442` já está nos FP. `mixed` marca ambiguidades ou múltiplas discrepâncias possíveis. |
| [gains.tsv](gains.tsv) | Leitura adicional de 15 ganhos. Compatibilidade aparente, diferença residual ou interpretação incerta. |
| [manifest.json](manifest.json) | Hashes dos artefatos e dos scripts, contagens de campos deslocados, valores e nulos. |

Em `cases.csv`, `status` conserva o desfecho original, `replay` registra estabilidade do escore e `full` compara todas as linhas como multiconjuntos de representações textuais. `gold_shape` e `pred_shape` descrevem o formato da saída. `strata` pode conter mais de um marcador. `minus30` e `minus365` indicam o resultado do par em cada cenário. `dir30` e `dir365` vão da referência para a previsão na mesma cópia. `test` e `recovered` documentam a investigação posterior à leitura. Campo em branco indica ausência de medição aplicável. Um contraexemplo exige igualdade integral original, execução válida e discrepância tanto no escore quanto nas linhas completas na mesma cópia. `same` indica somente concordância do avaliador.

## Reexecução com acesso autorizado aos insumos originais

Use o [ambiente registrado](environment.txt), [dependências](../../requirements-d1.txt) e as instruções dos dois estudos de origem. São necessários os bancos e avaliadores em `data/`, as previsões congeladas em `runs/baseline-d1/`, a auditoria e C.3 em `runs/transfer-2026-12-19/` e as previsões validadas em `runs/d1-transfer-2026-12-19/validated/`. O código verifica a identidade das entradas. Outra geração pode produzir SQL diferente. Mantenha a pasta de trabalho restrita, pois contém perguntas, SQL e valores. Nenhum dos comandos abaixo usa a API.

```bash
set -e
umask 077
study=experiments/2026-12-19-semantic
private=$(mktemp -d runs/semantic-replay.XXXXXXXX)
py=.venv/bin/python
"$py" -m research.semantic --out "$private"
"$py" -m research.semantic_probes --out "$private"
"$py" -m research.semantic_followup --out "$private"
"$py" -m research.semantic_freeze --out "$private" --study "$private/derived"
for file in cases.csv coverage.csv boolean.csv probes.csv mechanisms.csv manifest.json
do
    cmp "$study/$file" "$private/derived/$file"
done
```

1. [semantic.py](../../research/semantic.py) valida todas as referências, respeita a normalização original e repete as previsões executáveis nas respondíveis. A execução tem limite de 30 segundos em MIMIC-IV e 60 nos externos. A leitura do SQL de referência usa SQLGlot. O marcador temporal procura funções SQLite de data e hora ou datas ISO explícitas. Não cobre toda noção possível de tempo.
2. [semantic_probes.py](../../research/semantic_probes.py) ordena o SHA-256 de `20261219:{dataset}-{ordinal}:{estrato}`, em ordem crescente. Seleciona os 12 primeiros de cada estrato temporal por esquema e cinco ganhos. Testa todos os acertos booleanos e os acertos temporais selecionados. Recria cada cópia a partir do original em leitura, confere integridade e campos linha a linha, depois descarta a cópia.
3. A leitura técnica de pergunta e SQLs produziu os rótulos em TSV. Essa etapa interpretativa não é recriada por um comando. [semantic_followup.py](../../research/semantic_followup.py) testa as hipóteses posteriores, com a referência conhecida, e confirma a direção dos contraexemplos. Nunca importar esse código no agente.
4. [semantic_freeze.py](../../research/semantic_freeze.py) alinha os desfechos às duas versões originais e combina as anotações existentes com os resultados da nova execução. Interrupções podem alterar o conjunto elegível. Em caso de diferença, conservar a nova pasta, comparar os casos afetados e revisar qualquer amostra diferente em um estudo separado. Preservar esta versão.

A seleção de ganhos externos usa o status de C.3 na análise de sensibilidade à caixa e o de D.1 na principal, cujo conjunto de acertos é o mesmo de D.1 nessa sensibilidade. No avaliador externo original as grafias são convertidas para minúsculas. Não interpretar a amostra como ganho de EX sob esse avaliador.

## Conferência adicional de normalização

Para reproduzir a checagem posterior dos 22 acertos com representação integral diferente, execute no mesmo shell do replay privado. Em cada caso esperamos uma linha de cada lado. Assim não há efeito do limite de 100 linhas.

```bash
"$py" - "$private" <<'PY'
import sys
from pathlib import Path
from healthbench.database import execute
from healthbench.evaluation import scorers
from healthbench.prepare import EHR
from research.semantic_probes import records

_, scorer, _ = scorers()
cases = [r for r in records(Path(sys.argv[1]))
         if r["status"] == "correct_sql" and r["full"] == 0]
assert len(cases) == 22
for r in cases:
    assert r["dataset"] == "mimic_iv"
    a, b = [execute(EHR / "mimic_iv.sqlite", r[k]) for k in ("gold", "sql")]
    assert len(a) == len(b) == 1 and a != b
    assert scorer.process_answer(a) == scorer.process_answer(b)
print(len(cases))
PY
```
