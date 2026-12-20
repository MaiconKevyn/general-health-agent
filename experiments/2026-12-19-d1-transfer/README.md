# D.1 e NOCASE nas gerações externas de C.3

[Resultados](../../docs/resultados-d1-transferencia.md) · [Plano anterior à validação](protocol.md) · [Congelamento](preflight.sha256) · [Manifesto](manifest.json) · [Gerações originais](../2026-12-19-transfer/README.md) · [D.1 de desenvolvimento](../2026-12-19-d1/README.md)

## Reproduzir as tabelas sem dados ou API

Na raiz do repositório, com Python 3.12+, os comandos abaixo usam a biblioteca padrão e os arquivos versionados.

```bash
python3 -m research.transfer_tables
python3 -m research.external_d1_tables
shasum -a 256 -c experiments/2026-12-19-d1-transfer/preflight.sha256
shasum -a 256 -c experiments/2026-12-19-d1-transfer/supplements.sha256
```

- [outcomes.csv](outcomes.csv) contém uma linha por pergunta em ordem do teste original. `dataset` e `ordinal` relacionam os casos ao [controle C.3 congelado](../2026-12-19-transfer/outcomes.csv), que fornece família, rótulo, cobertura e custo. Nenhuma previsão, pergunta ou linha clínica é necessária para recompor as métricas.
- `c3`, `d1` e `nocase` são status sob normalização original. O prefixo `case_` identifica a sensibilidade preservando caixa nos literais verificados. O sufixo `_full` registra acerto comparando todas as linhas. O sufixo `_id` é local à pergunta e denota o SQL efetivo depois do pós-processamento. Identificadores iguais compartilham a mesma pontuação. Zero é a previsão histórica de C.3. `validation` descreve a decisão do validador e `fallback` enumera variantes para as quais o teste de sensibilidade manteve a consulta principal.
- [metrics.csv](metrics.csv) inclui EX, F1, RS, custo original, acertos sem truncamento e sem a referência nula. `distinct_from_c3` compara os SQLs efetivos dentro de cada modo. Não somar custos entre condições.
- [paired.csv](paired.csv) traz ganhos, perdas e saldo de `after` em relação a `before`. `shared` e `distinct` separam coincidência textual da família clínica com EHRSQL 2024 após normalização. Intervalos nas respondíveis usam os critérios do [estudo original](../2026-12-19-transfer/protocol.md). Sem mudança em nenhum par, a distribuição inteira é zero.
- [validation.csv](validation.csv) distingue os casos verificados, os SQLs modificados antes do avaliador e o número de substituições. `fresh_sql` soma execuções adicionais distintas dentro da pergunta para os dois modos, excluindo referências, verificações de grafia e testes posteriores. Os tempos locais incluem os casos pulados.
- [addendum.md](addendum.md) e [replay.md](replay.md) descrevem dois diagnósticos posteriores. [year_cases.csv](year_cases.csv) permite reconstruir [year_pairs.csv](year_pairs.csv) e [replay.csv](replay.csv) registra a reexecução dirigida. Esses arquivos têm hashes próprios e preservam o estudo principal.

## Reexecutar localmente

Requer o ambiente de [requirements-d1.txt](../../requirements-d1.txt), dados descritos no [estudo externo de A a C.3](../2026-12-19-transfer/README.md) e artefatos privados originais `runs/transfer-2026-12-19/audit.json` e `runs/transfer-2026-12-19/c3/`, incluindo configuração, auditoria, lista de casos e previsões. Não gerar novamente. O hash das 3.578 previsões deve corresponder ao manifesto anterior. Use uma pasta inédita.

```bash
(
  set -eu
  py=.venv/bin/python
  "$py" -m pip install -r requirements-d1.txt
  run=runs/replay-external-d1-01
  dest=experiments/replay-external-d1-01
  mkdir -m 700 "$run"
  "$py" -m research.external_d1 --out "$run"
  "$py" -m research.external_d1_freeze --runs "$run" --study "$dest"
  "$py" -m research.external_d1_tables --study "$dest"
  "$py" -m research.year_audit --runs "$run" --out "$run"
  "$py" -m research.external_replay --runs "$run" --out "$run/replay.csv"
)
```

Na rodada original o destino de execução foi `runs/d1-transfer-2026-12-19` e o de exportação foi `experiments/2026-12-19-d1-transfer`. Para retomar o processamento interrompido, repetir o comando `research.external_d1` no mesmo diretório privado. Cada intervenção é calculada sobre a previsão original. A avaliação só consulta o gabarito após a alteração. O comparador anterior limita a execução a 60 s e considera as primeiras 100 linhas. Tempo e carga podem alterar os hashes, falhas e resultados de uma repetição. Os dois diagnósticos selecionam os casos pelo estudo congelado, inclusive ao reexecutá-los em outra pasta. Não substituir as métricas publicadas.

Para testar o manuscrito e os suplementos, rode `.venv/bin/python -m pytest -q tests/test_external_d1.py tests/test_manuscript.py tests/test_d1.py`. As tabelas privadas podem conter informação sensível. A distribuição dos dados originais e a autorização para seu uso permanecem sujeitas aos termos das fontes.
