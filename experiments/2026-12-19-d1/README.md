# D.1 · Validação de valores na própria coluna

[Protocolo registrado](protocol.md) · [Ambiente](environment.txt) · [Resultados](../../docs/resultado-baseline-d1.md) · [Estudo anterior](../2026-12-19-c3/README.md)

São oito configurações de agente. O SQL da nova geração de C.3 foi avaliado em duas formas, original (C.3r) e com validação (D.1). As sete rodadas anteriores permanecem intactas. O histórico de C.3 serviu para formular a hipótese. O efeito direto da intervenção é D.1 menos C.3r. Todas as perguntas da nova geração já tinham sido usadas em desenvolvimento.

## 1. Recalcular os resultados

Com Python 3.12+ na raiz, sem dependências externas, API ou bases privadas, execute o comando abaixo.

```bash
python3 -m research.d1_tables
```

O [manifesto](manifest.json) identifica os arquivos e as execuções. [outcomes.csv](outcomes.csv) contém as 18.879 observações anteriores e duas avaliações para cada uma das 2.697 novas respostas. Há 21.576 gerações no total e 24.273 decisões de avaliação. O custo e os tokens de C.3r e D.1 referem-se à mesma geração e devem ser contabilizados uma vez só. [trace.csv](trace.csv) registra por ordinal as operações locais, o tempo em milissegundos e a família numérica atribuída pelo texto do modelo de pergunta clínica. A atribuição é posterior à geração e serve apenas à análise.

| Tabela | Interpretação |
|---|---|
| [metrics.csv](metrics.csv) | EX entre respondíveis, cobertura, abstenção, confiabilidade, custo e tempo da geração |
| [by_database.csv](by_database.csv) | Resultados desagregados por banco |
| [paired.csv](paired.csv) | Para o contraste principal, filtrar `before=c3r`, `after=d1`, `dataset=ehrsql` e `subset=answerable` |
| [validation.csv](validation.csv) | Perguntas verificadas e alteradas, número de literais substituídos ou ambíguos, falhas, ganhos, perdas e latências locais |
| [clinical_bootstrap.csv](clinical_bootstrap.csv) | Intervalo percentil de 95% para a diferença de EX em pontos percentuais. Reamostrar famílias inteiras com reposição, conservando os pares e o peso por pergunta. 10.000 réplicas, semente 20261219 |

O intervalo descreve heterogeneidade entre famílias nesta execução. Não inclui variação entre gerações ou instituições, nem corrige a seleção de hipóteses a partir dos mesmos dados. Use `python3 -m research.d1_tables --study caminho` para uma cópia do estudo.

## 2. Conferir os SQLs salvos

Use o mesmo ambiente e os [dados preparados](../../README.md#reproduzir-o-baseline-a). SQLGlot 30.41.0 está em [requirements-d1.txt](../../requirements-d1.txt), que inclui o ambiente de referência. Restaure as duas pastas privadas `runs/baseline-d1-raw` e `runs/baseline-d1`. Para verificar a exportação, os arquivos devem ser os originais, inclusive os tempos. Os comandos a seguir não geram respostas do modelo.

```bash
.venv/bin/python -m research.d1_freeze --runs runs --study runs/verificacao-d1-01
for f in outcomes.csv trace.csv validation.csv paired.csv metrics.csv by_database.csv clinical_bootstrap.csv manifest.json
do
  cmp "runs/verificacao-d1-01/$f" "experiments/2026-12-19-d1/$f"
done
```

Para reexecutar a validação local, copie o lote bruto para uma pasta inédita e execute novamente os comandos de validação, pontuação e exportação abaixo. Compare status, ganhos, perdas e SQL. O tempo local e por consequência alguns hashes mudarão. A execução pode atingir o limite de tempo do SQLite. Nenhum acerto é inferido só a partir do nome do operador.

## 3. Repetir com uma nova geração

Após preparar os dados e configurar uma chave autorizada para os benchmarks públicos, execute na raiz. Só `healthbench.run run` faz chamadas pagas. A implementação em duas etapas preserva o gerador C.3 e dá acesso ao controle sem fazer uma segunda chamada. Na rodada original, validação e avaliação acompanharam a chegada dos arquivos com `--wait 3600`. Depois da geração, o modo sequencial abaixo é equivalente quanto às entradas e independe do monitoramento. O protocolo exige os mesmos dados, modelo, SDK, configuração e revisão do gerador C.3.

```bash
(
  set -eu
  py=.venv/bin/python
  "$py" -m pip install -r requirements-d1.txt
  root=runs/repeticao-d1-01
  mkdir -m 700 "$root"
  raw="$root/baseline-d1-raw"
  out="$root/baseline-d1"
  "$py" -m healthbench.run audit --out "$raw"
  "$py" -m healthbench.run run --variant c3 --out "$raw" --workers 32 --model gpt-6-luna
  "$py" -m healthbench.d1 validate --source "$raw" --out "$out"
  "$py" -m healthbench.score --out "$raw" --workers 4
  "$py" -m healthbench.score --out "$out" --workers 4
  "$py" -m research.d1_freeze --runs "$root" --study experiments/repeticao-d1-01
  "$py" -m research.d1_report --runs "$root"
)
```

O [relatório local](../../runs/baseline-d1/report.html) contém consultas e perguntas, somente para revisão restrita. O modelo não recebe o SQL de referência, a família ou o resultado do avaliador. O validador acessa localmente a tabela apontada pela consulta, inclusive colunas que o perfil categórico omitiu. Não usar em dados sensíveis sem controle de acesso às colunas, governança e condições de privacidade apropriadas.

## 4. Análises posteriores à medição

O relatório de revisão gera também `runs/baseline-d1/fields.csv`. [A tabela congelada](fields.csv) agrupa consultas alteradas pelo conjunto de colunas substituídas, contando cada consulta uma vez. O [controle de caixa](nocase.csv) testa uma alternativa mais simples. Acrescenta `COLLATE NOCASE` aos literais originais em todos os locais conferidos, ignorando a decisão de unicidade. Mantém os demais casos com o mesmo SQL e reaproveita a pontuação deles. O rastro garante locais pareados. Isso não compara o custo de duas implementações independentes. Este controle foi escolhido após ver os resultados, não faz parte do protocolo primário e não muda as métricas congeladas. Executar com os artefatos privados originais e destino inédito.

```bash
.venv/bin/python -m research.d1_report
cmp runs/baseline-d1/fields.csv experiments/2026-12-19-d1/fields.csv
.venv/bin/python -m research.d1_control --out runs/verificacao-nocase.csv
cmp runs/verificacao-nocase.csv experiments/2026-12-19-d1/nocase.csv
shasum -a 256 -c experiments/2026-12-19-d1/supplements.sha256
```

Como no avaliador principal, o tempo limite pode afetar uma repetição. Para verificar os dois suplementos sem os bancos, os testes em `tests/test_d1.py` comparam contagens, transições e resultados por pergunta.

## 5. Auditoria e versão do artigo

A repetição da etapa local sobre as 2.697 gerações congeladas em 19/12/2026 reproduziu todas as previsões e rastros, exceto os tempos, excluídos da comparação. A reexportação das duas avaliações originais reproduziu os oito arquivos do manifesto e das tabelas byte a byte. A execução de `research.d1_tables` confere os hashes e refaz as tabelas sem dados clínicos ou API. Os hashes adicionais usam a [versão do artigo da rodada](../../paper/history/2026-12-19-d1.tex), preservada para que novas edições do texto não quebrem a verificação. Os arquivos de `preflight.sha256` incluem dados e artefatos privados, necessários apenas para a auditoria integral.
