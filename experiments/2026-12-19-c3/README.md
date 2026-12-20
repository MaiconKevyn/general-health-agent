# C.3 · Projeção, ranking e empates na mesma geração

[Protocolo anterior às chamadas](protocol.md) · [Hashes iniciais](preflight.sha256) · [Ambiente](environment.txt) · [Resultados e contrastes](../../docs/resultado-baseline-c3.md) · [Controle anterior](../2026-12-19-c2/README.md)

[combined.py](../../healthbench/combined.py) concatena as instruções de B.1 com [PROJECTION](../../healthbench/projection.py) e [RANKING](../../healthbench/ranking.py), nessa ordem. O mesmo [gerador de C.2](../../healthbench/sql_only.py) produz SQL ou nulo uma vez por pergunta. A composição não consulta previsões anteriores, rótulos ou o nome do conjunto. `config.json` registra o SHA-256 do sufixo concatenado e os hashes dos módulos. Uma rodada nova de C.3 completa o desenho 2 × 2 com B.1, C.1 e C.2. Os seis lotes anteriores permaneceram congelados.

## 1. Recalcular as tabelas sem rede ou chave

Na raiz, com Python 3.12 ou superior, execute o comando a seguir. A verificação dos seis arquivos centrais usa somente a biblioteca padrão.

```bash
python3 -m research.tables --study experiments/2026-12-19-c3
```

| Arquivo | Uso |
|---|---|
| [manifest.json](manifest.json) | Versão 5. Configurações, hashes, provas de alinhamento dos lotes e versão do avaliador. |
| [outcomes.csv](outcomes.csv) | 18.879 observações pareadas por conjunto e ordinal a partir de 1. As 16.182 anteriores preservam a ordem e os resultados do estudo de C.2. |
| [metrics.csv](metrics.csv) | 21 linhas de resultados por variante e conjunto. EX usa apenas perguntas respondíveis. RS inclui abstenções. |
| [by_database.csv](by_database.csv) | 224 linhas cobrindo 32 bancos. |
| [paired.csv](paired.csv) | 21 pares, com 147 linhas no total. Filtre `after=c3` e `subset=answerable` para EX, ou `unanswerable` para acertos de abstenção. |
| [patterns.csv](patterns.csv) | Padrões conjuntos de acerto em B, B.1, B.2, C.1, C.2 e C.3. Cada posição vale 1 quando correta. |
| [factorial.csv](factorial.csv) | Acertos por célula, soma aditiva esperada, diferença observada e interação em pontos percentuais. Uma linha por conjunto e condição de resposta. |

O [registro de hashes dos suplementos](supplements.sha256) permite conferir os recortes, a análise de ranking e o código correspondente. O arquivo de verificação inicial inclui caminhos privados de ambiente, dados e auditoria. Os hashes identificam os arquivos locais utilizados, sem necessidade de incluir textos clínicos ou previsões no Git.

Em `factorial.csv`, `answerable=1` usa os acertos de execução. A linha com `answerable=0` usa as recusas corretas entre as 232 irrespondíveis. A coluna `additive` calcula C.1 + C.2 − B.1 em acertos. A coluna `interaction` subtrai essa quantidade de C.3. A conversão em pontos percentuais divide a diferença pelo tamanho do grupo e multiplica por 100. É um contraste descritivo entre quatro gerações nos mesmos casos. A soma aditiva é uma referência aritmética.

## 2. Reavaliar as previsões sem gerar novos SQLs

Siga a [preparação original](../2026-12-19/README.md#2-reexecutar-os-sqls-salvos-sem-chamar-o-modelo) e restaure as sete pastas privadas em `runs/`. Use um destino inexistente. A primeira instrução verifica as entradas. A segunda reexecuta todos os lotes e sinaliza inclusive mudanças de categoria por timeout.

```bash
study=experiments/2026-12-19-c3
python -m research.replay --study "$study" --check-only
python -m research.replay --study "$study" --out runs/replay-c3-01 --workers 4
```

### Suplementos após a pontuação

- [clinical-subsets.csv](clinical-subsets.csv) mostra acertos das sete variantes. Ganhos e perdas comparam C.3 com B.1. As 167 referências clínicas com DENSE_RANK e as 764 outras respondíveis formam uma partição. As demais linhas são recortes que podem se sobrepor, incluindo as 12 divergências recuperadas ao alterar somente a política de empates no diagnóstico de B.1. O zero de B.1 nesses 12 casos resulta da seleção retrospectiva.
- [ranking.csv](ranking.csv) separa a função gerada da correção da resposta. Em cada conjunto ou recorte, `n` inclui todas as respondíveis. `executed` exclui recusas, saídas inválidas e erros de execução. `dense_sql` mede previsões com a função DENSE_RANK, excluindo comentários e textos literais. `dense_correct` conta quais dessas previsões acertaram. A presença do operador não informa se a entidade, o filtro, a chave de ordenação ou o particionamento estão corretos.
- `dense_gain_vs_b1` e `dense_loss_vs_b1` medem as trocas em relação a B.1 **apenas nas previsões da variante com essa função**. O recorte depende da saída e muda por variante. As colunas `gain_vs_c1` e `loss_vs_c1` consideram todo o conjunto ou recorte da linha.
- No grupo clínico de ranking denso, as referências das previsões executadas têm uma coluna. Os campos de largura contam saídas de uma coluna, rankings densos com uma coluna ou colunas extras e divergências com colunas extras, respectivamente. O SQLite informa a largura sem materializar resultados. O diagnóstico não modifica a pontuação.
- Os campos finais `first_gain` e `first_loss` medem uma análise posterior aos resultados, motivada pela largura de C.2. O teste conserva somente a primeira coluna das linhas devolvidas e reaplica o comparador clínico. Perguntas com uma coluna ficam inalteradas. As contagens medem mudanças contra a própria variante no recorte de 167 casos e não entram na pontuação principal.

Para recalcular os dois suplementos, com os mesmos dados, anotações e previsões, execute os comandos abaixo em uma pasta inédita. A dependência SQLGlot é usada apenas no diagnóstico de B.1. O procedimento não envia dados ao modelo.

```bash
study=experiments/2026-12-19-c3
python -m pip install sqlglot==30.41.0
python -m research.diagnose_b1 --out runs/probes-c3-01
python -m research.cohorts --study "$study" --probes runs/probes-c3-01/ehrsql.csv --output runs/probes-c3-01/clinical-subsets.csv
python -m research.ranking --study "$study" --output runs/probes-c3-01/ranking.csv
cmp runs/probes-c3-01/clinical-subsets.csv "$study/clinical-subsets.csv"
cmp runs/probes-c3-01/ranking.csv "$study/ranking.csv"
```

## 3. Repetir a geração

Somente a etapa `healthbench.run run` faz chamadas pagas. Use um ambiente com autorização para enviar perguntas, esquemas e candidatos do benchmark ao provedor. Para uma nova repetição de C.3 com controles originais, use os comandos abaixo após preparar os dados e configurar a chave. As referências às seis pastas históricas evitam alterá-las. Para uma repetição completa, execute [a receita das seis variantes](../2026-12-19-c2/README.md#3-repetir-a-geração) em uma pasta nova e use essa pasta como `root`, omitindo o bloco que cria os links.

```bash
(
  set -eu
  root=runs/combined-01
  mkdir "$root"
  for dir in baseline baseline-b baseline-b1 baseline-b2 baseline-c1 baseline-c2
  do
    ln -s "$PWD/runs/$dir" "$root/$dir"
  done
  out="$root/baseline-c3"
  python -m healthbench.run audit --out "$out"
  cmp "$out/dataset.json" "$root/baseline-b1/dataset.json"
  cmp "$out/audit.json" "$root/baseline-b1/audit.json"
  python -m healthbench.run run --out "$out" --variant c3 --workers 32 --model gpt-6-luna
  python -m healthbench.score --out "$out" --workers 4
  python -m healthbench.report --out "$out" --compare "$root/baseline" "$root/baseline-b" "$root/baseline-b1" "$root/baseline-b2" "$root/baseline-c1" "$root/baseline-c2"
  python -m research.freeze --include-c3 --runs "$root" --study experiments/combined-01
  python -m research.tables --study experiments/combined-01
)
```

Para retomar uma interrupção, repita apenas o comando de geração com os mesmos parâmetros e diretório, seguido das etapas seguintes. Não reutilize pastas de estudos concluídos. A geração não fixa semente nem temperatura e o identificador do provedor não especifica uma revisão imutável. Uma nova execução pode divergir.

## Verificação da rodada

Foram salvas 2.697 respostas com identificadores distintos do provedor, uma por pergunta, incluindo 2.452 consultas SQL e 245 abstenções. Nenhuma saída inválida ou plano emitido. A avaliação local com quatro trabalhadores foi executada duas vezes, durante a geração e após o último arquivo. Os dois processos usaram o mesmo código. Os arquivos de casos, resumos, comparações e relatórios HTML coincidiram byte a byte. As referências clínicas foram auditadas e as pontuações RS conferidas com o avaliador original. O procedimento confirma a reavaliação das mesmas previsões. Uma nova geração continua sujeita à variabilidade do modelo.

As primeiras 16.182 observações preservam as seis execuções originais. Use `shasum -a 256 -c experiments/2026-12-19-c3/supplements.sha256` a partir da raiz para verificar os suplementos e o código desta versão. A conferência adicional de `preflight.sha256` exige os artefatos privados de auditoria e diagnóstico. Os módulos de exportação evoluíram entre os estudos. Confira hashes históricos de código no pacote preservado de cada rodada.

A cópia local em `runs/paper-c3/` separa as fontes e tabelas (`healthbench-combined.zip`) das execuções privadas (`private-runs-combined.zip`). Os bancos e a chave ficam fora dos dois arquivos. O pacote privado contém previsões e deve permanecer restrito. Antes de distribuir as fontes ou tabelas, revisar os termos dos conjuntos e os diagnósticos derivados. O [manuscrito](../../paper/main.tex) também foi compilado no Solaris.
