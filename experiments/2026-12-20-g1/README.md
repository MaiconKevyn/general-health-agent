# G.1 · Autocorreção com EXPLAIN

[Protocolo anterior à geração](protocol.md) · [Resultados](metrics.csv) · [Revisões, tempo e tokens](diagnostics.csv) · [Pares por pergunta](outcomes.csv) · [Hashes](receipt.json)

## Resultado medido no SIHRD9 v3.2

**G.1 recuperou seis acertos e preservou os 151 acertos de D.1.** A EX subiu 1,50 ponto percentual. O teste de McNemar bilateral exato deu p = 0,03125. A intervenção só revisa consultas que falharam na compilação, o que limita as oportunidades de perda. O valor de p descreve os pares observados neste conjunto. Uma avaliação independente ainda seria necessária para concluir generalização.

| Condição | EX | CM | Exatos | Executados | Abstenções | Fácil | Média | Difícil | Muito difícil |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 | 151/400 (37,75%) | 45,08% | 145 | 312 | 0 | 77 | 41 | 25 | 8 |
| G.1 | 157/400 (39,25%) | 40,59% | 151 | 352 | 45 | 79 | 44 | 25 | 9 |

As últimas quatro colunas contam acertos em 100 perguntas. Em ambas as condições, seis resultados foram aceitos com colunas extras e nenhum por conversão de séries. Os seis ganhos foram exatos após normalização. Os 400 SQLs iniciais regenerados e as 400 classificações de D.1 coincidiram com os da [rodada anterior](../2026-12-20-qwen400/README.md). O zero-shot histórico teve 145 acertos e não foi gerado novamente.

### Da compilação ao resultado

- Das 400 consultas, 315 passaram na verificação inicial e uma foi bloqueada sem revisão. Das 84 revisadas, 78 tinham erros de resolução de nomes ou tipos, quatro de catálogo e duas de sintaxe.
- **40 das 84 revisões compilaram e executaram.** Seis produziram um resultado aceito (15% das 40). As 34 restantes aumentaram de 161 para 195 o número de execuções com resultado divergente. Os seis acertos vieram de erros de resolução. Quatro envolveram o ano e dois a sigla da unidade federativa.
- As 44 revisões restantes incluíram 34 novos erros de compilação, nove saídas sem SQL e um bloqueio. Somadas ao bloqueio inicial, foram 45 abstenções. A queda do CM reflete em parte a atribuição de zero sem SQL, enquanto consultas inválidas no controle podiam receber crédito parcial. Entre as consultas que passaram na verificação, duas excederam o tempo de execução e uma atingiu o limite de resultado.

A nova rodada teve 400 chamadas iniciais e 84 adicionais (+21%). Houve 757.082 tokens de entrada e 56.559 de saída na primeira etapa, mais 187.784 e 13.153 nas revisões. A inferência acumulou 71 min 15 s iniciais e 17 min 44 s adicionais, sem cobrança de API. As 484 chamadas terminaram normalmente. O Mac compartilhou a GPU com outro modelo durante parte da rodada.

### Diagnóstico posterior sobre datas

Entre as 34 revisões executadas com resultado divergente, 21 citavam apenas a data de internação dentre as duas datas, enquanto a referência citava apenas a de alta. Em uma reexecução guiada pelo gabarito, trocar apenas esses identificadores produziu oito resultados exatos, um aceito com colunas extras e 12 divergentes. Esses nove aceites ficam fora da EX de G.1. O recorte usa o gabarito e pode incluir perguntas ambíguas. A análise sugere investigar como o agente seleciona a data do evento sem impor uma convenção de um banco a outros esquemas.

Para reproduzir apenas o diagnóstico depois de `score`, com as mesmas variáveis da rodada privada, use `python -m research.g1_date_audit --out "$out" --source "$src" --db "$db"`. O módulo não altera os SQLs salvos e permanece separado da geração.

## Como funciona

O [agente](../../healthbench/g1.py) recebe o SQL de C.3 após a validação de grafia D.1. Em SQLite verifica a consulta com `EXPLAIN QUERY PLAN` sob o mesmo autorizador de leitura usado na execução. O [adaptador do SIHRD9](../../research/g1_repair.py) aplica a política de acesso do estudo anterior antes de usar `EXPLAIN` em DuckDB, com orçamento de cinco segundos para a verificação. A geração nunca recebe o plano ou o resultado da consulta.

Em um erro de compilação reparável, o modelo recebe o contexto original, o SQL, a primeira linha do diagnóstico (até 400 caracteres) e, se disponíveis, até 12 nomes de tabelas e colunas identificados nos metadados pelo [localizador de colunas](../../healthbench/linking/column_owners.py). Uma única chamada adicional produz uma consulta completa ou recusa. O agente repete a validação de grafia e a verificação local. Uma revisão que falha não é executada. A consulta inicial que compila é preservada, mesmo que sua interpretação seja incorreta.

O experimento usa o mesmo contrato JSON nas duas etapas. Faz 400 novas chamadas iniciais e congela as decisões antes de pontuar. O D.1 de controle e G.1 compartilham a mesma primeira geração. A pontuação local é reaproveitada quando o SQL é idêntico no par. Não há revisão por divergência com a referência nem por erro ocorrido apenas em tempo de execução. O estudo usa o conjunto de desenvolvimento do SIHRD9 e não mede transferência a outras bases.

## Ler as tabelas

- EX inclui resultados aceitos pelo avaliador v3.2 de 400 perguntas respondíveis. Uma abstenção conta como erro. O modo exato exige o mesmo número de colunas após normalização. O avaliador pode aceitar colunas adicionais ou séries convertidas. A concordância com a referência neste banco não prova equivalência semântica.
- CM é a média do [CM-DAVINT v1](../2026-12-20-cm/README.md) sobre os SQLs devolvidos, com zero sem SQL. Uma consulta que não compila pode receber pontuação parcial no controle.
- Cada posição é o ordinal a partir de zero no manifesto. Em `diagnostics.csv`, `attempts`, `passed`, `executed` e `accepted` contam somente as revisões solicitadas, aprovadas na nova checagem, executadas e aceitas. Os campos de tokens e tempos com prefixo `repair_` ficam vazios por pergunta sem revisão. O tempo de revisão `review_s` já inclui as chamadas adicionais.
- O único teste estatístico é o de McNemar bilateral exato para EX total. A análise é exploratória. As perguntas podem compartilhar padrões e a rodada histórica orientou a escolha da técnica. O controle mede o ganho do procedimento inteiro, que inclui uma nova chamada.

## Conferência offline

```bash
python3 -m research.g1_tables
```

O comando confere o pareamento e reconstrói as tabelas a partir dos desfechos. Não acessa o banco, o modelo ou os textos privados.

## Repetir com dados autorizados

Usar o ambiente de D.1, o Ollama e o modelo do protocolo. Ajustar os caminhos do banco e do avaliador. Na auditoria anterior à geração, a primeira tentativa atingiu o limite de disco temporário de 8 GB. A auditoria integral foi reiniciada com seis threads, 20 GB de memória e 12 GB temporários. A avaliação dos SQLs do modelo manteve o limite original de 8 GB temporários.

```bash
set -e
source .venv/bin/activate
model=qwen2.5-coder:14b-instruct-q4_K_M
ollama pull "$model"
src="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/g1-XXXXXXXX")
(cd "$src" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.g1 prepare --out "$out" --source "$src" --db "$db"
python -m research.g1 initial --out "$out" --source "$src" --db "$db"
python -m research.g1 repair --out "$out" --source "$src" --db "$db"
ollama stop "$model"
python -m research.g1 score --out "$out" --source "$src" --db "$db"
```

Em caso de interrupção, repetir a etapa `initial`, `repair` ou `score` na mesma pasta. Cada resposta é salva separadamente. Usar um diretório novo para uma nova medição e manter os arquivos privados fora do Git.
