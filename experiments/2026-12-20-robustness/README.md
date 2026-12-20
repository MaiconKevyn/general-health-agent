# RSQ-1 · Robustez semântica das consultas congeladas

[Resultados e interpretação](../../docs/robustez-semantica.md) · [Plano local](protocol.md) · [Execução](execution.md) · [Análises posteriores](sensitivity.md) · [Estudo anterior](../2026-12-19-semantic/README.md)

O teste compara os SQLs já processados do D.1 e da referência em oito cópias independentes de cada banco. A execução de referência usa os SQLs originais, sem mudanças na normalização do avaliador. Nenhuma consulta volta ao modelo. O plano é exploratório e não foi pré-registrado externamente.

## Recalcular sem banco, API ou pacotes externos

Da raiz do projeto, com Python 3.12 ou superior, execute os comandos abaixo. O verificador lê os rótulos em CSV, confere o manifesto semântico anterior e reconstrói as tabelas. Não executa SQL nesta etapa.

```bash
python3 -m research.robust_tables
shasum -a 256 -c experiments/2026-12-20-robustness/supplements.sha256
```

### Explorar a sobreposição dos cenários

O [gerador do relatório](../../research/robust_report.py) usa apenas a biblioteca padrão e exporta um HTML autônomo com frequências de combinações de desfechos, sem IDs ou textos de perguntas. Escolha um nome de arquivo novo. Abra o HTML no navegador e use os controles para selecionar o esquema e as intervenções. O painel mantém o denominador de pares elegíveis.

```bash
python3 -m research.robust_report --out runs/robustez.html
```

| Arquivo | Como interpretar |
|---|---|
| [pairs.csv](pairs.csv) | Uma linha por pergunta e cenário, inclusive os itens excluídos do denominador primário. O código segue a [auditoria anterior](../2026-12-19-semantic/cases.csv). Não contém comandos, resultados brutos ou identificadores de pacientes. |
| [features.csv](features.csv) | Indicadores sintáticos por lado. `case_ops` indica presença de COLLATE NOCASE, LOWER, UPPER ou LIKE. `order_limit` indica ORDER BY e LIMIT em um mesmo SELECT. `extreme` indica MIN ou MAX. As operações podem estar em subconsultas. |
| [summary.csv](summary.csv) | União dos contraexemplos por esquema, número de perguntas tocadas, controles, cobertura, casos completos e recuperação dos contraexemplos prévios. |
| [scenarios.csv](scenarios.csv) | Contagens por intervenção. Cada linha usa o subconjunto elegível, incluindo as falhas na coluna própria. `ref_only` indica que apenas a saída da referência mudou em uma divergência confirmada. |
| [overlap.csv](overlap.csv) | Perguntas com divergência exclusiva do cenário ou compartilhada com algum outro. |
| [sensitivity.csv](sensitivity.csv) | União por grupo de intervenções e após retirar comparações que só diferem por vazio/nulo ou proximidade numérica. |
| [interventions.csv](interventions.csv) | Linhas modificadas ou inseridas em cada cópia. Cada linha é contada uma vez, ainda que mudem vários campos. |
| [manifest.json](manifest.json) | SHA-256 dos arquivos, módulos de análise e manifesto de origem. |

### Dicionário de desfechos

O campo `control` exige `stable`. A elegibilidade usa também `full=1` na auditoria de origem. Os indicadores `changed_ref` e `changed_pred` comparam cada saída ao respectivo controle pela assinatura de todas as tuplas ordenadas por representação textual, incluindo repetição de linhas. Não preservam a ordem original. `changed` conta perguntas com alguma alteração de resposta observada em cenário válido. Uma consulta pode ler linhas modificadas sem mudar a resposta final.

| `state` | Significado |
|---|---|
| `same` | Concordância pelo avaliador e nas saídas completas. |
| `different` | Divergência nas duas comparações, repetida em conexão nova com resultados estáveis. |
| `normalized` | O avaliador aceita o par, embora as saídas completas difiram. |
| `format` | Somente o avaliador aponta discrepância. |
| `failure` ou `unstable` | Falha de execução ou repetição inconsistente. |

`detail` classifica apenas os pares `different`. Em `flip_0_1` e `flip_1_0` a primeira posição representa a referência na cópia e a segunda representa D.1. `ref_absent` e `pred_absent` distinguem qual lado não devolveu informação. `empty_null` opõe zero linhas a linhas só com nulos. `null_count` indica que ambos os lados estão ausentes, mas a estrutura diverge. `numeric_close` compara dois escalares numéricos com diferença absoluta de até 0,000001 na unidade de saída. `other` reúne as demais diferenças. Esses rótulos descrevem saídas, não atribuem responsabilidade.

Uma pergunta entra em `witnesses` se tiver ao menos um contraexemplo, mesmo que outro cenário seja inconclusivo. `all_same` exige `same` em todos. `inconclusive` cobre o restante. `complete` exige os oito cenários válidos e inclui divergências exclusivas de normalização ou formato, relatadas à parte. O rótulo `boolean` vem da expressão externa e do escalar original, independentemente da forma que a saída assume na cópia.

## Repetir a execução SQL com insumos privados

Use o [ambiente registrado](environment.txt), [dependências de D.1](../../requirements-d1.txt) e as entradas da [auditoria anterior](../2026-12-19-semantic/README.md). São necessários os dados e avaliadores publicados nas revisões originais, as previsões de desenvolvimento em `runs/baseline-d1`, a auditoria e as gerações de C.3 em `runs/transfer-2026-12-19` e as previsões validadas em `runs/d1-transfer-2026-12-19/validated`. Não é necessário restaurar os SQLs intermediários da revisão técnica. A verificação dos hashes rejeita fontes diferentes. O código de construção das cópias é específico aos três esquemas preparados, incluindo seus campos, chaves e tipos.

Reserve pelo menos 3 GB extras de espaço temporário. Use uma pasta privada inédita. Os SQLs, hashes de resultados e bancos sintéticos são restritos. Após exportação e verificação, as cópias SQLite são descartáveis. Alterações de carga podem afetar o tempo limite. Preserve divergências em uma nova pasta, sem substituir os resultados deste estudo.

```bash
set -e
umask 077
py=.venv/bin/python
study=experiments/2026-12-20-robustness
mkdir -p runs
out=$(mktemp -d runs/robust-replay.XXXXXXXX)
shasum -a 256 -c "$study"/inputs.sha256
shasum -a 256 -c "$study"/execution.sha256
"$py" -m research.robust_prepare --out "$out"
"$py" -m research.robust_run --out "$out" --workers 10
"$py" -m research.robust_freeze --out "$out" --study "$out/derived"
python3 -m research.robust_tables --study "$out/derived"
for file in pairs.csv features.csv interventions.csv summary.csv scenarios.csv overlap.csv sensitivity.csv manifest.json
do
    cmp "$study/$file" "$out/derived/$file"
done
```

Uma retomada de `robust_run` requer o mesmo diretório, a mesma configuração e os mesmos insumos. O comando reutiliza cenários já gravados. Para repetir todo o trabalho, recomece com um diretório novo. Executar os testes com `.venv/bin/python -m pytest -q tests/test_robustness.py`. Para reproduzir em outro commit use a revisão do Git correspondente à publicação deste estudo.

## Implementação

- [robust_instances.py](../../research/robust_instances.py) constrói cada cópia do zero, sem acionadores, e confere integridade física, campos e quantidades. O teste de grafia altera somente as colunas listadas em `MIMIC_LABELS` e `EICU_LABELS`. Horários clínicos nas cópias de datas mudam pela mesma quantidade de dias. O teste de ausência usa apenas colunas que aceitam nulo, o que exclui o resultado laboratorial obrigatório do eICU.
- [robust_prepare.py](../../research/robust_prepare.py) alinha os 4.741 itens clínicos aos registros congelados, recupera o par de SQLs dos acertos e verifica as fontes. [robust_run.py](../../research/robust_run.py) reexecuta o controle, verifica o resultado da referência e mede os oito cenários com o executor de leitura do projeto.
- [robust_freeze.py](../../research/robust_freeze.py) exporta somente indicadores sem textos dos casos. [robust_tables.py](../../research/robust_tables.py) valida cobertura, unicidade, direção e agregação. O agente não importa esses módulos.
