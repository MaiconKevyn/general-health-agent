# H.1 · Decisão temporal em seis amostras com GPT-6 Luna

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Pares sem texto](paired.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

O controle utiliza as mesmas evidências de H.1 em cada conjunto. Apenas o SIHRD9 dispõe de um dicionário aprovado para F.6. Nos cinco conjuntos SQLite, a comparação usa F.3 e H.1 sem documentação. A amostra de 100 por conjunto é de desenvolvimento. Os avaliadores e os denominadores variam entre partições.

| Conjunto | Controle | Respondíveis | EX controle → H.1 | Ganhos / perdas | CM controle → H.1 | Recusas corretas |
|---|---|---:|---:|---:|---:|---:|
| SIHRD9 | F.6 | 100 | 80,00% → 82,00% | 8 / 6 | 46,12% → 45,90% | — |
| Spider | F.3 | 100 | 76,00% → 73,00% | 1 / 4 | 45,86% → 46,43% | — |
| BIRD Mini-Dev | F.3 | 100 | 48,00% → 44,00% | 8 / 12 | 36,52% → 36,54% | — |
| MIMIC-IV | F.3 | 80 | 51,25% → 46,25% | 2 / 6 | 34,54% → 34,38% | 17 → 18 de 20 |
| eICU | F.3 | 67 | 40,30% → 41,79% | 6 / 5 | 22,96% → 23,82% | 28 → 26 de 33 |
| MIMIC-III | F.3 | 67 | 35,82% → 38,81% | 4 / 2 | 19,47% → 19,57% | 26 → 27 de 33 |

Os cinco conjuntos sem dicionário tiveram 21 ganhos e 29 perdas sobre 414 respondíveis. H.1 melhorou em eICU e MIMIC-III e piorou em Spider, BIRD e MIMIC-IV. Nas 86 irrespondíveis houve 71 recusas corretas em cada condição, com quatro ganhos e quatro perdas. Nenhum dos seis contrastes de EX atingiu o limiar de 5% após a correção de Holm. Isso não estabelece equivalência entre as condições.

As 1.100 novas respostas consumiram 3.584.929 tokens de entrada e 764.522 de saída. A geração com até 24 chamadas simultâneas levou 4 min 30 s. O custo estimado às tarifas históricas do projeto foi US$ 0,8292, dos quais US$ 0,4836 para H.1 e US$ 0,3456 para F.3. O custo histórico de F.6 aparece em separado no CSV de consumo. Os tempos de geração por pergunta são medianas e percentis 95 em segundos. A execução local é adicional.

Recomendamos manter H.1 experimental. O ganho no SIHRD9 coexistiu com regressões em perguntas sem data. Uma alternativa para uma próxima rodada é ativar o plano temporal somente em perguntas que dependam da escolha entre eventos concorrentes.

## O que mudou no SIHRD9

O resultado de 82/100 inclui 74 correspondências exatas e oito aceites com colunas adicionais. A F.6 tinha 72 exatas e oito com colunas adicionais. O saldo exato também veio de oito ganhos e seis perdas, em pares parcialmente diferentes. O CM caiu de 46,12% para 45,90%. Cada variante teve uma abstenção. Houve duas falhas de execução em F.6 e uma em H.1.

A inspeção que motivou H.1 encontrou 11 falhas comuns às variantes anteriores. H.1 recuperou seis, cinco exatas e uma com colunas adicionais. Nas sete com divergência temporal, usou a data de competência nas sete. Uma ainda não passou por exibir códigos de diagnóstico. Na pergunta de controle que exige a data de entrada, preservou o acerto e a data explícita. Fora das 11, houve dois ganhos e seis perdas. O saldo no recorte explorado superestima o que vimos no restante da amostra.

| Fonte declarada pela H.1 | Perguntas | Ganhos | Perdas |
|---|---:|---:|---:|
| Convenção documentada | 20 | 7 | 0 |
| Evento explícito | 18 | 1 | 1 |
| Sem eixo temporal | 62 | 0 | 5 |

A divisão depende do plano produzido por H.1. Ela descreve esta coleta e não é uma decisão de roteamento disponível antes de gerar. Em cinco perdas sem eixo temporal houve diferenças de apresentação. Em quatro, o agente retornou códigos sem suas descrições. Na quinta, dois nomes de colunas diferiam apenas em maiúsculas e minúsculas. Em reexecuções locais exploratórias, projetar as descrições preservando a ordenação ou separar os nomes recuperou as cinco. A outra perda foi uma abstenção diante de uma dúvida sobre cobertura geográfica. As modificações orientadas pela referência ficaram fora das métricas.

## Limites da verificação temporal

Nas 600 respostas H.1, a verificação encontrou os nomes planejados em 256 consultas, registrou 246 planos sem papel temporal, 83 abstenções gerais e 12 ambiguidades. Um SQL não pôde ser analisado e seguiu para o avaliador. Dois SQLs foram bloqueados por ausência de um nome previsto. Em reexecução local com o bloqueio desativado, o resultado do BIRD divergiu e o do eICU foi aceito. Neste último, o plano inseriu um espaço no nome da coluna e o SQL usou a grafia correta. A verificação estrita pode, portanto, recusar uma resposta válida. Não alteramos as previsões.

Essas análises não isolam o efeito dos campos do plano, do prompt ou da verificação. Com uma resposta por condição, variação de geração também pode produzir trocas fora do alvo. A comparação com F.6 usa uma coleta anterior. As perguntas são relacionadas, os avaliadores diferem e a escolha das 11 falhas foi retrospectiva. Uma próxima ablação pode testar uma decisão prévia de quando ativar o planejamento temporal, sem usar resultados, IDs ou a decisão de H.1 retrospectivamente.

## Reprodução

Para verificar as tabelas sem chaves, bancos ou SDK, use `python3 -m research.h1_tables`. O comando recalcula as métricas e o custo a partir dos pares publicados. Ele não reexecuta consultas.

Para repetir o experimento, prepare o ambiente D.1, os [bancos e as auditorias das amostras](../2026-12-21-samples/README.md), os [artefatos de F.6](../2026-12-21-semantics/README.md) e o [avaliador v3.2](../2026-12-20-sihrd9/README.md). Defina os caminhos `base` e `prior` das duas coletas privadas. O exemplo usa os caminhos desta máquina.

`generate` envia perguntas, esquemas, perfis, relógios quando aplicáveis e, no SIHRD9, candidatos de vocabulários autorizados e definições filtradas à API da OpenAI. Requer autorização e gera custo. O agente não recebe referências, IDs ou resultados do avaliador. O banco e as linhas retornadas permanecem locais.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h1-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
prior="$PWD/runs/f456-luna-fJuFN4fm"
export PYTHONPATH="$base/deps:$PWD"
args=(--out "$out" --source "$PWD/../../text-to-sql-chatbot" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$prior")
python -m healthbench.cm --prepare
python -m research.h1 prepare "${args[@]}"
python -m research.h1 generate "${args[@]}" --workers 24
python -m research.h1 score "${args[@]}"
```

Retome a etapa interrompida com a mesma pasta e parâmetros. Cada resposta é salva atomicamente e associada ao hash da entrada. A pontuação confere os recibos das gerações e salva por par de pergunta e variante. Para uma nova coleta, use uma pasta inédita. Na rodada original a execução em leitura do SIHRD9 acompanhou as respostas disponíveis, com a mesma função de avaliação. A pontuação SQLite também usou processos locais concorrentes com os mesmos limites de tempo. A etapa final conferiu os hashes das previsões e reutilizou os resultados locais. A concorrência pode afetar consultas próximas do tempo limite. O comando acima também funciona com a execução inteiramente posterior à coleta.

No agente SQLite, use `python -m healthbench.semantic_ask "$db" "$pergunta" --variant h1`. Acrescente `--dictionary "$dictionary"` apenas para definições autorizadas. A chamada tem custo. O plano separa o evento, os nomes das colunas temporais e a fonte da decisão. A verificação local testa presença de nomes na árvore SQL, sem resolver linhagem ou certificar que a coluna correta foi usada em cada filtro. Quando o analisador não consegue verificar, os limites de execução continuam ativos.
