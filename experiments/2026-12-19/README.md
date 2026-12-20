# Estudo exploratório de 19/12/2026

[Guia e interpretação](../../docs/guia-experimentos-cbms.md) · [Projeto](../../README.md)

Uma geração por variante e pergunta. A, B e B.2 foram avaliados nos mesmos 2.697 casos, com 2.465 gabaritos SQL e 232 perguntas irrespondíveis. Esta documentação foi criada retrospectivamente. Os comandos partem da raiz do projeto em macOS ou Linux.

## Auditoria da reprodução

Em 19/12/2026 foram verificados os três arquivos de origem baixados, as duas revisões externas e os hashes dos bancos locais. A auditoria foi refeita e o arquivo de gabaritos auditados coincidiu byte a byte. Os dados já estavam em disco. A disponibilidade de um novo download não foi testada. O ambiente reconstruído a partir do arquivo de versões passou em `pip check` e nos 52 testes, incluindo os de integração com os bancos.

A restauração das previsões e resultados originais em diretório separado reproduziu os quatro CSVs e o manifesto por exportação independente. Em outro diretório, uma reexecução completa dos SQLs salvos com quatro trabalhadores preservou a decisão de acerto ou erro em **8.091 de 8.091** observações. Não houve novas gerações.

| Verificação | A | B | B.2 |
|---|---:|---:|---:|
| Decisões de acerto ou erro idênticas | 2.697 | 2.697 | 2.697 |
| Classificações detalhadas idênticas | 2.697 | 2.697 | 2.696 |
| `cases.csv` e `summary.json` idênticos byte a byte | Sim | Sim | Não |

A única diferença ocorreu no BIRD, ordinal 63 em B.2. No original, o SQLite interrompeu a consulta pelo limite de tempo de 30 segundos. Na reexecução, a consulta terminou com resultado divergente. Assim, B.2 teve 24 erros SQL e 211 resultados divergentes originalmente, contra 23 e 212 na reavaliação. O total permaneceu em 227/500 acertos. Os hashes de B.2 na reexecução foram `6e70d755f1945a7cdd920b3ee8f6e4f10e86e2f9cf6425e24a77ed5c97d4d93b` para os casos e `81ebf89a4a7d18e5972f7e94fb3e235cbae9edd3f3b5a5e887c5a63d06a1656f` para o resumo. O verificador estrito sinalizou essa diferença conforme esperado. Os artefatos de referência preservam as classificações originais. Para o próximo estudo, relatar interrupções separadamente e controlar carga e concorrência.

## 1. Recalcular as tabelas sem API nem dados

Use Python 3.12+ com a biblioteca padrão. A opção de saída grava cópias em uma pasta nova. Omita a opção para apenas verificar.

```bash
python3 -m research.tables --output runs/tabelas-01
```

O [script](../../research/tables.py) verifica o SHA-256 das observações, refaz as agregações, confere pareamento e compara os arquivos recalculados byte a byte com as tabelas do estudo. Esta etapa assume as classificações de cada previsão. Não executa SQL. Os hashes detectam diferenças em relação ao manifesto local. A autenticidade da versão depende de preservar externamente a revisão ou o checksum do pacote.

| Arquivo | Unidade e conteúdo |
|---|---|
| [outcomes.csv](outcomes.csv) | 8.091 linhas. Chave composta por variante, conjunto e ordinal a partir de 1 na ordem de leitura. Mesmo ordinal identifica a mesma pergunta entre variantes de uma partição. Inclui nome do banco, respondibilidade, status, segundos de geração, tokens de entrada e saída e estimativa em USD. Sem perguntas, SQL, planos, IDs originais ou resultados clínicos. |
| [metrics.csv](metrics.csv) | Nove linhas, uma por variante e conjunto. As contagens por status são mutuamente exclusivas. Campos vazios indicam métricas inaplicáveis. |
| [by_database.csv](by_database.csv) | 96 linhas para os 32 bancos em cada uma das três variantes. |
| [paired.csv](paired.csv) | 21 linhas. Três pares, nos recortes aplicáveis de cada conjunto. `all` inclui abstenções corretas. Para EX use `answerable`. Ganho é erro → acerto, perda é acerto → erro, delta em pontos percentuais é 100 × saldo / n. |
| [manifest.json](manifest.json) | Hashes dos CSVs, entradas e referências, versões de Python e SQLite, revisões externas, configuração histórica por variante, impressões digitais das previsões, avaliador, resultados privados e arquivo de dependências. |

As estimativas de custo por caso vêm do avaliador. As tabelas públicas somam esses valores. Para rederivar custos a partir de uso e cache, é preciso o nível 2. Os relatórios históricos de diagnóstico usam também análises exploratórias, SQLs e notas manuais. Eles não são regenerados por este comando.

## 2. Reexecutar os SQLs salvos sem chamar o modelo

Use CPython 3.14.6 com SQLite 3.50.4, Git e curl. O [arquivo de versões](../../requirements-lock.txt) foi reconstruído no macOS arm64 e testado em ambiente limpo. Python e a biblioteca SQLite vinculada ao interpretador são verificados pelo protocolo, fora do controle do pip. Confira os termos dos [dados](../../README.md#protocolo) antes de executar a preparação.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-lock.txt
python -m pip check
python -c 'import platform, sqlite3; print(platform.python_version(), sqlite3.sqlite_version)'
python -m healthbench.prepare
python -m pytest -q
```

A preparação usa a rede quando faltam arquivos. O restante desta etapa funciona localmente. São necessárias as pastas privadas `runs/baseline`, `runs/baseline-b` e `runs/baseline-b2`. Cada uma contém `config.json`, `dataset.json`, `audit.json` e `predictions/*.json`. O modo de conferência também requer `cases.csv` e `summary.json`. Em uma restauração, extraia o arquivo privado apenas em uma cópia de trabalho nova e autorizada.

```bash
python -m research.replay --check-only
python -m research.replay --out runs/replay-01 --workers 4
python -m research.replay --runs runs/replay-01 --check-only
```

O [replay](../../research/replay.py) refaz a auditoria em pasta nova, confere entradas e previsões, copia os dados necessários, executa o avaliador e compara os hashes de cada CSV e resumo com o manifesto. `--check-only` verifica arquivos existentes sem reexecutar as consultas. Se houver diferença, investigue os casos divergentes, inclusive os limites de execução. Não substitua o original. O tempo de geração e os tokens vêm dos registros históricos.

## 3. Repetir as gerações com uma nova amostra do modelo

Requer a instalação acima e uma chave em `OPENAI_API_KEY`. Há custo e envio externo da pergunta, DDL, relógio quando aplicável e, para B e B.2, de candidatos. Revise a autorização de uso antes de executar. Escolha uma pasta inédita por repetição. Este exemplo reproduz a concorrência histórica. Para um novo estudo de latência, iguale a concorrência e documente a mudança.

```bash
(
  set -eu
  run=runs/repeticao-01
  mkdir -p runs
  mkdir "$run"
  for variant in a b b2
  do
    case "$variant" in
      a) dir=baseline; workers=16 ;;
      b) dir=baseline-b; workers=32 ;;
      b2) dir=baseline-b2; workers=32 ;;
    esac
    python -m healthbench.run audit --out "$run/$dir"
    python -m healthbench.run run --variant "$variant" --workers "$workers" \
      --model gpt-6-luna --out "$run/$dir"
    python -m healthbench.score --workers 4 --out "$run/$dir"
  done
  python -m healthbench.report --out "$run/baseline-b2" \
    --compare "$run/baseline" "$run/baseline-b"
  python -m research.freeze --runs "$run" --study experiments/repeticao-01
  python -m research.tables --study experiments/repeticao-01
)
```

Para retomar uma interrupção, repita os comandos da variante pendente na mesma pasta com os mesmos parâmetros. O bloco inteiro exige pasta nova. O [exportador](../../research/freeze.py) é específico deste desenho completo A/B/B.2 sem pista externa e com custo registrado. Valida o alinhamento, hashes e métricas. Uma amostra parcial, outra matriz de variantes ou mudança de preço/modelo requer protocolo próprio. A exportação preserva os estudos anteriores.

## Antes de outro experimento

Registre em uma ficha do novo estudo a hipótese, métrica primária, partições protegidas, critérios de exclusão, número de repetições, identificador de código, datas UTC, modelo solicitado e devolvido, parâmetros explícitos e padrões do provedor, concorrência, limites, ambiente e custos. Guarde comandos, logs e previsões com acesso restrito. Aponte o README do estudo para as tabelas e explique diferenças. Para novos baselines, mantenha o leitor deste formato disponível.

O arquivo local de código e o de previsões são separados. O primeiro reproduz o nível 1. O segundo pode conter dados sensíveis em SQLs, planos e scripts exploratórios. Nunca envie o segundo para o Git, artigo ou serviço público. Mantenha cópia privada controlada conforme as licenças. Uma cópia no mesmo disco não protege contra perda do equipamento.
