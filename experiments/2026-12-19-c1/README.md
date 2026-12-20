# C.1 · Projeção dinâmica em uma geração

[Protocolo anterior às chamadas](protocol.md) · [Hashes iniciais](preflight.sha256) · [Comparação e interpretação](../../docs/resultado-baseline-c1.md) · [Estudo anterior](../2026-12-19-b1/README.md)

C.1 acrescenta o bloco [PROJECTION](../../healthbench/projection.py) à mensagem de sistema de B.1. O modelo escolhe os campos visíveis de acordo com a solicitação. Não acrescentamos campos ao JSON, chamadas de planejamento, exemplos, regras por banco, seleção automática de uma coluna ou alteração de empates. A comparação principal é C.1 menos B.1 nas 931 perguntas respondíveis do EHRSQL valid. O protocolo foi definido após examinar os erros das quatro configurações anteriores. Um lote por configuração, sem partição confirmatória.

## 1. Recalcular as tabelas sem rede ou chave

Na raiz, com Python 3.12 ou superior, execute o comando a seguir. A verificação dos cinco arquivos centrais usa somente a biblioteca padrão.

```bash
python3 -m research.tables --study experiments/2026-12-19-c1
```

| Arquivo | Uso |
|---|---|
| [manifest.json](manifest.json) | Versão 3. Configurações, hashes, provas de alinhamento dos lotes e versão do avaliador. |
| [outcomes.csv](outcomes.csv) | 13.485 observações pareadas por conjunto e ordinal a partir de 1. As 10.788 anteriores preservam a ordem e os resultados da ablação de B.1. |
| [metrics.csv](metrics.csv) | 15 linhas de resultados por variante e conjunto. EX usa apenas perguntas respondíveis. RS inclui abstenções. |
| [by_database.csv](by_database.csv) | 160 linhas cobrindo 32 bancos. |
| [paired.csv](paired.csv) | Dez pares de configurações. Filtre `after=c1` e `subset=answerable` para EX, ou `unanswerable` para acertos de abstenção. |
| [patterns.csv](patterns.csv) | Padrões conjuntos de acerto em B, B.1, B.2 e C.1. Cada posição vale 1 quando correta. |

O [registro de hashes dos suplementos](supplements.sha256) permite conferir os recortes, a análise de largura e o código correspondente. O arquivo de verificação inicial inclui caminhos privados de ambiente, dados e auditoria. Os hashes identificam os arquivos locais utilizados, sem necessidade de incluir textos clínicos ou previsões no Git.

## 2. Reavaliar as previsões sem gerar novos SQLs

Siga a [preparação original](../2026-12-19/README.md#2-reexecutar-os-sqls-salvos-sem-chamar-o-modelo) e restaure as cinco pastas privadas em `runs/`. Use um destino inexistente. A primeira instrução verifica as entradas. A segunda reexecuta todos os lotes e sinaliza inclusive mudanças de categoria por timeout.

```bash
study=experiments/2026-12-19-c1
python -m research.replay --study "$study" --check-only
python -m research.replay --study "$study" --out runs/replay-c1-01 --workers 4
```

### Suplementos após a pontuação

- [clinical-subsets.csv](clinical-subsets.csv) mede os mesmos recortes da ablação anterior e as 76 divergências clínicas em que a projeção de uma medida recuperava o resultado de B.1. Ganhos e perdas agora comparam C.1 com B.1. Os recortes podem se sobrepor. O recorte das 76 perguntas depende das previsões históricas e seleciona erros conhecidos de B.1.
- [projection-width.csv](projection-width.csv) usa os metadados de uma consulta externa com `LIMIT 0` para medir o número de colunas inclusive em resultados vazios. Inclui as respondíveis executadas com sucesso nas duas versões, excluindo recusas e erros de execução. Separa referências de uma coluna e de várias. `width_fixed` e `width_broken` contam mudanças na concordância do número de colunas. `ex_gains_fixed` e `ex_losses_broken` contam mudanças simultâneas de acerto e largura na mesma direção. Largura igual não garante campos, valores, duplicação ou ordem corretos.

Para recalcular os dois suplementos, com os mesmos dados, anotações e previsões, execute os comandos abaixo em uma pasta inédita. A dependência SQLGlot é usada apenas no diagnóstico de B.1. O procedimento não envia dados ao modelo.

```bash
study=experiments/2026-12-19-c1
python -m pip install sqlglot==30.41.0
python -m research.diagnose_b1 --out runs/probes-b1-01
python -m research.cohorts --study "$study" --probes runs/probes-b1-01/ehrsql.csv --output runs/probes-b1-01/clinical-subsets.csv
python -m research.projection --study "$study" --output runs/probes-b1-01/projection-width.csv
cmp runs/probes-b1-01/clinical-subsets.csv "$study/clinical-subsets.csv"
cmp runs/probes-b1-01/projection-width.csv "$study/projection-width.csv"
```

## 3. Repetir a geração

Somente a etapa `healthbench.run run` faz chamadas pagas. Use um ambiente com autorização para enviar perguntas, esquemas e candidatos do benchmark ao provedor. Para uma nova repetição de C.1 com controles originais, use os comandos abaixo após preparar os dados e configurar a chave. As referências às quatro pastas históricas evitam alterá-las. Para uma repetição completa, execute [a receita das quatro variantes](../2026-12-19-b1/README.md#repetir-do-zero) em uma pasta nova e use essa pasta como `root`, omitindo o bloco que cria os links.

```bash
(
  set -eu
  root=runs/projection-01
  mkdir "$root"
  for dir in baseline baseline-b baseline-b1 baseline-b2
  do
    ln -s "$PWD/runs/$dir" "$root/$dir"
  done
  out="$root/baseline-c1"
  python -m healthbench.run audit --out "$out"
  cmp "$out/dataset.json" "$root/baseline-b1/dataset.json"
  cmp "$out/audit.json" "$root/baseline-b1/audit.json"
  python -m healthbench.run run --out "$out" --variant c1 --workers 32 --model gpt-6-luna
  python -m healthbench.score --out "$out" --workers 4
  python -m healthbench.report --out "$out" --compare "$root/baseline" "$root/baseline-b" "$root/baseline-b1" "$root/baseline-b2"
  python -m research.freeze --include-c1 --runs "$root" --study experiments/projection-01
  python -m research.tables --study experiments/projection-01
)
```

Para retomar uma interrupção, repita apenas o comando de geração com os mesmos parâmetros e diretório, seguido das etapas seguintes. Não reutilize pastas de estudos concluídos. A geração não fixa semente nem temperatura e o identificador do provedor não especifica uma revisão imutável. Uma nova execução pode divergir.


## Verificações desta execução

As auditorias e os arquivos de entrada de B.1 e de C.1 coincidiram byte a byte. A conferência das previsões encontrou 2.697 identificadores distintos de resposta em C.1, o mesmo número de colunas vinculadas por pergunta nas quatro condições com busca e nenhuma resposta com plano em C.1. Os 2.456 SQLs e as 241 abstenções foram avaliados duas vezes, uma acompanhando os arquivos salvos e outra após a geração completa. Os arquivos de casos e resumos de C.1 coincidiram byte a byte. A comparação com as respostas publicadas do EHRSQL e os dois valores de penalidade passou nas duas execuções.

O [ambiente observado](environment.txt) registra a saída de pip freeze no início da geração. O arquivo corresponde ao hash de runs/paper-c1/environment.txt no registro inicial. Para verificar os suplementos preservados no repositório, use o comando abaixo na raiz.

```bash
shasum -a 256 -c experiments/2026-12-19-c1/supplements.sha256
```
