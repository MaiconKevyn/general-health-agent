# Ablação do planejamento explícito em 19/12/2026

[Análise dos resultados](../../docs/resultado-baseline-b1.md) · [Estudo original](../2026-12-19/README.md) · [Protocolo anterior às chamadas](protocol.md) · [Hashes iniciais](preflight.sha256)

A ordem experimental é A, B, B.2 e depois B.1. A ordem analítica é A, B, B.1, B.2. Apenas B.1 gerou novas previsões nesta rodada. O controle foi desenhado depois de observar B.2. Cada variante tem uma execução por pergunta, sem repetições independentes. Os números servem para desenvolvimento.

| Contraste | Mantido constante | Alteração |
|---|---|---|
| B − A | Gerador e esquema integral | Candidatos lexicais |
| B.1 − B | Candidatos e resposta JSON só com SQL ou nulo | Instruções de entidade, granularidade, agrupamento, projeção, ranking e booleanos |
| B.2 − B.1 | Mesmas instruções semânticas e candidatos | Obrigação de emitir o plano, referências ao plano no prompt e validação conjunta de plano e SQL |

Em B.1 a frase de projeção usa `In the final SELECT` no lugar de `In output_columns`. Removemos as instruções exclusivas da emissão do plano. O [teste de igualdade](../../tests/test_planning.py) compara o restante literalmente. O agente ainda pode realizar planejamento interno. Não há como distingui-lo neste desenho.

## Recalcular as tabelas

Na raiz, com Python 3.12 ou superior, sem rede, chave nem bases.

```bash
python3 -m research.tables --study experiments/2026-12-19-b1
```

| Arquivo | Interpretação |
|---|---|
| [outcomes.csv](outcomes.csv) | 10.788 observações. Use conjunto e ordinal, com ordenação iniciada em 1, para parear variantes. Sem perguntas, planos, SQL ou linhas clínicas. |
| [metrics.csv](metrics.csv) | 12 linhas por variante e conjunto. EX divide os acertos SQL pelas respondíveis. RS inclui as abstenções corretas. |
| [by_database.csv](by_database.csv) | 128 linhas, quatro configurações em 32 bancos. |
| [paired.csv](paired.csv) | Seis pares de configurações. O saldo é a diferença entre ganhos e perdas de `after` em relação a `before`. Para EX filtre `answerable`. |
| [patterns.csv](patterns.csv) | Oito combinações binárias de acerto para B, B.1 e B.2 por conjunto e condição de respondibilidade. Por exemplo, 0/1/1 identifica erros de B corrigidos nas duas variantes. |
| [manifest.json](manifest.json) | Versão 2. Hashes dos cinco CSVs, configurações por lote, referências, versões e arquivos usados para verificar a reavaliação. |

O protocolo e os hashes iniciais documentam a execução local. Os caminhos sob `runs/` precisam dos artefatos privados para verificação. A verificação dos cinco CSVs funciona sem eles. O protocolo foi registrado antes das gerações de B.1 e depois da análise de A, B e B.2.

### Recortes diagnósticos complementares

O [CSV clínico](clinical-subsets.csv) é um suplemento separado dos cinco CSVs verificados pelo manifesto. Ele reproduz subgrupos antigos e compara B.2 menos B.1 nos campos de ganho, perda e saldo. Para recalculá-lo, use também a partição valid do EHRSQL preparada localmente, as anotações originais e o inventário de erros de B. Nenhuma previsão privada é necessária.

```bash
python3 -m research.cohorts --study experiments/2026-12-19-b1 --output runs/clinical-check.csv
cmp runs/clinical-check.csv experiments/2026-12-19-b1/clinical-subsets.csv
```

## Verificar as previsões e reavaliar

Prepare o ambiente com [as versões e instruções originais](../2026-12-19/README.md#2-reexecutar-os-sqls-salvos-sem-chamar-o-modelo). São necessárias as pastas privadas de A, B, B.1 e B.2. Os comandos abaixo verificam os arquivos existentes e depois reexecutam os SQLs em uma nova pasta, sem chamar o modelo.

```bash
python -m research.replay --study experiments/2026-12-19-b1 --check-only
python -m research.replay --study experiments/2026-12-19-b1 --out runs/replay-ablation-01
```

O verificador estrito sinaliza inclusive trocas entre resultado divergente e timeout. Preserve o resultado original. Investigue diferenças de acerto e de categoria separadamente.

## Repetir do zero

Depois da preparação, exporte `OPENAI_API_KEY` em ambiente autorizado. Os quatro comandos de geração dentro do laço fazem chamadas pagas. Os conjuntos são públicos, mas o texto, os esquemas e candidatos são enviados ao provedor. Para repetir apenas B.1 e usar os três lotes históricos, use a [receita do README](../../README.md#reproduzir-o-baseline-b1). O bloco completo exige diretórios inéditos.

```bash
(
  set -eu
  run=runs/ablation-01
  mkdir -p runs
  mkdir "$run"
  for variant in a b b1 b2
  do
    dir="$run/baseline-$variant"
    workers=32
    if [ "$variant" = a ]; then
      dir="$run/baseline"
      workers=16
    fi
    python -m healthbench.run audit --out "$dir"
    python -m healthbench.run run --out "$dir" --variant "$variant" --workers "$workers" --model gpt-6-luna
    python -m healthbench.score --out "$dir" --workers 4
  done
  python -m healthbench.report --out "$run/baseline-b1" --compare "$run/baseline" "$run/baseline-b" "$run/baseline-b2"
  python -m research.freeze --include-b1 --runs "$run" --study experiments/ablation-01
  python -m research.tables --study experiments/ablation-01
)
```

Use o mesmo comando de geração e a mesma pasta para retomar apenas a variante interrompida. O modelo não tem revisão imutável identificada e não foi fixada uma semente. Novas gerações podem divergir. Para reproduzir as tabelas históricas, use o primeiro comando desta página.

## Auditoria executada

A nova rodada de B.1 gerou 2.697 respostas distintas por identificador do provedor, com 2.456 consultas, 241 abstenções e nenhuma saída inválida. O avaliador comparou os resultados do EHRSQL às respostas e funções publicadas. A segunda avaliação de B.1 usou os mesmos arquivos de previsão, quatro trabalhadores e uma pasta de saída separada. Os arquivos de casos e resumo ficaram idênticos byte a byte. O teste de regressão também compara as 8.091 linhas anteriores com as do estudo original. A reexecução histórica de A, B e B.2 está documentada no [primeiro estudo](../2026-12-19/README.md).
