# C.2 · Ranking e empates em uma geração

[Protocolo anterior às chamadas](protocol.md) · [Hashes iniciais](preflight.sha256) · [Ambiente](environment.txt) · [Comparação e interpretação](../../docs/resultado-baseline-c2.md) · [Estudo anterior](../2026-12-19-c1/README.md)

C.2 acrescenta o bloco [RANKING](../../healthbench/ranking.py) à mensagem de sistema de B.1. Uma única geração devolve SQL ou nulo. O modelo decide o significado de top k, posição e desempate de acordo com a solicitação. A hipótese favorece os primeiros k valores distintos com todos os empates quando o pedido é por escore e não há limite explícito de linhas. C.2 não incorpora o bloco de projeção de C.1. Não há plano emitido, resposta escolhida pela referência ou correção posterior. Estudo de desenvolvimento com as partições anteriores, um lote por variante e cinco lotes históricos reutilizados.

## 1. Recalcular as tabelas sem rede ou chave

Na raiz, com Python 3.12 ou superior, execute o comando a seguir. A verificação dos cinco arquivos centrais usa somente a biblioteca padrão.

```bash
python3 -m research.tables --study experiments/2026-12-19-c2
```

| Arquivo | Uso |
|---|---|
| [manifest.json](manifest.json) | Versão 4. Configurações, hashes, provas de alinhamento dos lotes e versão do avaliador. |
| [outcomes.csv](outcomes.csv) | 16.182 observações pareadas por conjunto e ordinal a partir de 1. As 13.485 anteriores preservam a ordem e os resultados da ablação de C.1. |
| [metrics.csv](metrics.csv) | 18 linhas de resultados por variante e conjunto. EX usa apenas perguntas respondíveis. RS inclui abstenções. |
| [by_database.csv](by_database.csv) | 192 linhas cobrindo 32 bancos. |
| [paired.csv](paired.csv) | Quinze pares de configurações. Filtre `after=c2` e `subset=answerable` para EX, ou `unanswerable` para acertos de abstenção. |
| [patterns.csv](patterns.csv) | Padrões conjuntos de acerto em B, B.1, B.2, C.1 e C.2. Cada posição vale 1 quando correta. |

O [registro de hashes dos suplementos](supplements.sha256) permite conferir os recortes, a análise de ranking e o código correspondente. O arquivo de verificação inicial inclui caminhos privados de ambiente, dados e auditoria. Os hashes identificam os arquivos locais utilizados, sem necessidade de incluir textos clínicos ou previsões no Git.

## 2. Reavaliar as previsões sem gerar novos SQLs

Siga a [preparação original](../2026-12-19/README.md#2-reexecutar-os-sqls-salvos-sem-chamar-o-modelo) e restaure as seis pastas privadas em `runs/`. Use um destino inexistente. A primeira instrução verifica as entradas. A segunda reexecuta todos os lotes e sinaliza inclusive mudanças de categoria por timeout.

```bash
study=experiments/2026-12-19-c2
python -m research.replay --study "$study" --check-only
python -m research.replay --study "$study" --out runs/replay-c2-01 --workers 4
```

### Suplementos após a pontuação

- [clinical-subsets.csv](clinical-subsets.csv) mostra acertos das seis variantes. Ganhos e perdas comparam C.2 com B.1. As 167 referências clínicas com DENSE_RANK e as 764 outras respondíveis formam uma partição. As demais linhas são recortes que podem se sobrepor, incluindo as 12 divergências recuperadas ao alterar somente a política de empates no diagnóstico de B.1. O zero de B.1 nesses 12 casos resulta da seleção retrospectiva.
- [ranking.csv](ranking.csv) separa a função gerada da correção da resposta. Em cada conjunto ou recorte, `n` inclui todas as respondíveis. `executed` exclui recusas, saídas inválidas e erros de execução. `dense_sql` mede previsões com a função DENSE_RANK, excluindo comentários e textos literais. `dense_correct` conta quais dessas previsões acertaram. A presença do operador não informa se a entidade, o filtro, a chave de ordenação ou o particionamento estão corretos.
- `dense_gain_vs_b1` e `dense_loss_vs_b1` medem as trocas em relação a B.1 **apenas nas previsões da variante com essa função**. O recorte depende da saída e muda por variante. As colunas `gain_vs_c1` e `loss_vs_c1` consideram todo o conjunto ou recorte da linha.
- No grupo clínico de ranking denso, as referências das previsões executadas têm uma coluna. Os campos de largura contam saídas de uma coluna, rankings densos com uma coluna ou colunas extras e divergências com colunas extras, respectivamente. O SQLite informa a largura sem materializar resultados. O diagnóstico não modifica a pontuação.
- Os campos finais `first_gain` e `first_loss` medem uma análise posterior aos resultados, motivada pela largura de C.2. O teste conserva somente a primeira coluna das linhas devolvidas e reaplica o comparador clínico. Perguntas com uma coluna ficam inalteradas. As contagens medem mudanças contra a própria variante no recorte de 167 casos e não entram na pontuação principal.

Para recalcular os dois suplementos, com os mesmos dados, anotações e previsões, execute os comandos abaixo em uma pasta inédita. A dependência SQLGlot é usada apenas no diagnóstico de B.1. O procedimento não envia dados ao modelo.

```bash
study=experiments/2026-12-19-c2
python -m pip install sqlglot==30.41.0
python -m research.diagnose_b1 --out runs/probes-c2-01
python -m research.cohorts --study "$study" --probes runs/probes-c2-01/ehrsql.csv --output runs/probes-c2-01/clinical-subsets.csv
python -m research.ranking --study "$study" --output runs/probes-c2-01/ranking.csv
cmp runs/probes-c2-01/clinical-subsets.csv "$study/clinical-subsets.csv"
cmp runs/probes-c2-01/ranking.csv "$study/ranking.csv"
```

## 3. Repetir a geração

Somente a etapa `healthbench.run run` faz chamadas pagas. Use um ambiente com autorização para enviar perguntas, esquemas e candidatos do benchmark ao provedor. Para uma nova repetição de C.2 com controles originais, use os comandos abaixo após preparar os dados e configurar a chave. As referências às cinco pastas históricas evitam alterá-las. Para uma repetição completa, execute [a receita das cinco variantes](../2026-12-19-c1/README.md#3-repetir-a-geração) em uma pasta nova e use essa pasta como `root`, omitindo o bloco que cria os links.

```bash
(
  set -eu
  root=runs/ranking-01
  mkdir "$root"
  for dir in baseline baseline-b baseline-b1 baseline-b2 baseline-c1
  do
    ln -s "$PWD/runs/$dir" "$root/$dir"
  done
  out="$root/baseline-c2"
  python -m healthbench.run audit --out "$out"
  cmp "$out/dataset.json" "$root/baseline-b1/dataset.json"
  cmp "$out/audit.json" "$root/baseline-b1/audit.json"
  python -m healthbench.run run --out "$out" --variant c2 --workers 32 --model gpt-6-luna
  python -m healthbench.score --out "$out" --workers 4
  python -m healthbench.report --out "$out" --compare "$root/baseline" "$root/baseline-b" "$root/baseline-b1" "$root/baseline-b2" "$root/baseline-c1"
  python -m research.freeze --include-c2 --runs "$root" --study experiments/ranking-01
  python -m research.tables --study experiments/ranking-01
)
```

Para retomar uma interrupção, repita apenas o comando de geração com os mesmos parâmetros e diretório, seguido das etapas seguintes. Não reutilize pastas de estudos concluídos. A geração não fixa semente nem temperatura e o identificador do provedor não especifica uma revisão imutável. Uma nova execução pode divergir.



## Verificação da rodada

Foram salvas 2.697 respostas com identificadores distintos do provedor, incluindo 2.459 consultas e 238 abstenções. O avaliador executou os mesmos SQLs em dois diretórios de avaliação. Um processo acompanhou os arquivos salvos durante a geração e outro começou com o lote completo. Os CSVs de casos e os resumos de C.2 coincidiram byte a byte. O EHRSQL foi conferido com as respostas publicadas e o avaliador de confiabilidade. O procedimento repete a avaliação das previsões e não mede variabilidade entre gerações.

Para conferir os hashes dos suplementos no código desta rodada, execute `shasum -a 256 -c experiments/2026-12-19-c2/supplements.sha256`. A verificação inicial também depende dos artefatos privados originais. As versões de código anteriores permanecem nos pacotes históricos locais de cada rodada. Verifique os hashes de código do estudo de C.1 dentro da respectiva versão preservada, pois os módulos de exportação evoluíram.
