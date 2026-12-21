# H.2 · Ativação condicional do plano temporal

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares sem texto](paired.csv) · [Simulação](replay.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

H.2 usa os dois planejadores anteriores sem alterar suas mensagens. Antes da única geração, o [seletor](../../healthbench/conditional.py) busca sinais temporais na pergunta e verifica se uma tabela plausível tem pelo menos dois campos de tempo. Com ambas as condições, usa H.1. Nos demais casos mantém o plano F.3 e as mesmas evidências, inclusive as definições de F.6 quando disponíveis. Foram 251 ativações, 272 perguntas sem sinal temporal e 77 sem concorrência detectada. Cada caso recebeu uma resposta nova de GPT-6 Luna.

## Resultados nas seis amostras de desenvolvimento

EX usa as respondíveis. As duas últimas colunas mostram ganhos e perdas de H.2 em número de perguntas. O controle com a mesma documentação é F.6 no SIHRD9 e F.3 nos demais. F.6 requer dicionário autorizado e só está disponível no SIHRD9.

| Amostra | Ativas em 100 | Respondíveis | EX F.3 | EX F.6 | EX H.1 | EX H.2 | vs. H.1 | vs. controle |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 37 | 100 | 60,00% | 80,00% | 82,00% | 87,00% | 7 / 2 | 9 / 2 |
| Spider | 0 | 100 | 76,00% | — | 73,00% | 72,00% | 1 / 2 | 1 / 5 |
| BIRD Mini-Dev | 17 | 100 | 48,00% | — | 44,00% | 50,00% | 13 / 7 | 9 / 7 |
| MIMIC-IV | 67 | 80 | 51,25% | — | 46,25% | 43,75% | 0 / 2 | 1 / 7 |
| eICU | 63 | 67 | 40,30% | — | 41,79% | 40,30% | 3 / 4 | 3 / 3 |
| MIMIC-III | 67 | 67 | 35,82% | — | 38,81% | 38,81% | 3 / 3 | 4 / 2 |

Somando apenas para conferência, H.2 obteve 297 acertos em 514 respondíveis, com 27 ganhos e 20 perdas frente a H.1 (290) e 27 ganhos e 26 perdas frente aos controles de contexto equivalente (296). As cinco amostras sem dicionário somam seis acertos a menos que F.3. As métricas diferem entre os avaliadores. Nenhum dos 12 contrastes principais atingiu 5% após Holm. No SIHRD9, H.2 contra F.6 deu p bilateral de 0,0654 e p ajustado de 0,7852. Os 28 ganhos e uma perda contra F.3 nesse banco incluem a mudança de documentação.

| Amostra | CM controle | CM H.1 | CM H.2 | Recusas corretas, controle / H.1 / H.2 |
|---|---:|---:|---:|---:|
| SIHRD9 | 46,12% | 45,90% | 45,34% | — |
| Spider | 45,86% | 46,43% | 45,67% | — |
| BIRD Mini-Dev | 36,52% | 36,54% | 37,22% | — |
| MIMIC-IV | 34,54% | 34,38% | 33,24% | 17 / 18 / 18 de 20 |
| eICU | 22,96% | 23,82% | 24,55% | 28 / 26 / 27 de 33 |
| MIMIC-III | 19,47% | 19,57% | 19,20% | 26 / 27 / 28 de 33 |

H.2 recusou corretamente 73 de 86 irrespondíveis e tentou 13. Nas respondíveis, teve 481 execuções, 19 abstenções e 14 falhas, contra 480, 26 e oito em H.1. CM mede componentes do SQL. Concordância com a referência na execução não demonstra equivalência semântica.

## O que a rota explica

No SIHRD9, H.2 acertou as 37 perguntas com planejamento temporal ativo, contra 28 na F.6. Com a rota desligada, acertou 50 de 63 contra 52 na F.6. Das 11 falhas que motivaram H.1, as sete com divergência temporal passaram, incluindo uma com colunas adicionais. O caso de controle com data explícita de entrada permaneceu correto. As seis regressões anteriores de H.1 frente a F.6 passaram nesta coleta. O modo exato total registrou 76 acertos, ante 74 de H.1 e 72 de F.6.

Nas duas novas perdas frente a F.6 o plano temporal estava desligado. Uma ordenação usou uma coluna ausente do agrupamento e outra consulta omitiu uma fonte complementar de categorias. Duas sondagens posteriores, ajustando respectivamente a ordenação e o catálogo, produziram aceites exatos. Essas edições diagnósticas ficaram fora das métricas. O conjunto foi explorado durante o desenvolvimento.

**Simulação com respostas antigas.** Escolher H.1 ou o controle histórico de acordo com as rotas pré-fixadas produz 87 acertos no SIHRD9, mas a nova rodada ganhou duas perguntas e perdeu duas em relação a essa simulação. Em Spider, mesmo sem ativação, houve um ganho e cinco perdas frente ao mesmo prompt de F.3. Na soma descritiva a simulação deu 304 acertos, contra 297 medidos. A variação entre gerações e os limites de execução impedem atribuir toda troca à decisão de rota.

A ativação por sinais lexicais é uma heurística bilíngue. Pode confundir anos com códigos, ignorar eventos implícitos ou identificar duas datas irrelevantes. O teste de concorrência é restrito à mesma tabela. Sem correspondência lexical de tabela, considera o esquema inteiro. Recomendamos preservar H.2 como ablação e repetir os contrastes em dados independentes antes de adotar um padrão.

## Reprodução e custo

Na raiz, `python3 -m research.h2_tables` reconstrói as tabelas com os [desfechos de H.1](../2026-12-21-h1/) e o [histórico do SIHRD9](../2026-12-21-semantics/). A verificação não exige SDK, chamadas ou bancos. Os pares são numerados na ordem das amostras. Os campos `on` e `off` nos contrastes contam apenas respondíveis.

Para repetir a coleta, use os ambientes e dados de [H.1](../2026-12-21-h1/README.md) e os mesmos artefatos privados, incluindo o manifesto de respostas de H.1. A etapa inicial verifica os hashes publicados. Para reabrir o coletor histórico de H.1 com seu manifesto original, use o commit `feabc36`, pois a lista de módulos do agente mudou. O coletor de H.2 confere as entradas originais sem alterá-las.

`generate` envia perguntas, esquema, perfil, relógio opcional e, quando aplicável, candidatos e definições filtradas à API da OpenAI. Requer autorização e gera custo. O banco, as referências e os resultados permanecem locais. Nesta rodada 600 respostas levaram 2 min 33 s de geração com até 24 chamadas simultâneas. Foram 2.016.758 tokens de entrada, 1.680.432 em cache e 430.532 de saída. Estimativa de US$ 0,2732 pelas tarifas históricas do projeto. O cache afeta a comparação de custo. As medianas e percentis 95 do CSV de consumo são segundos por chamada.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h2-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$PWD/../../text-to-sql-chatbot" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h1 "$PWD/runs/h1-luna-20261221" --out "$out")
python -m research.h2 prepare "${args[@]}"
python -m research.h2 generate "${args[@]}" --workers 24
python -m research.h2 score "${args[@]}"
python -m research.h2_tables --export "$out"
```

Use `score --follow` com os mesmos argumentos em outro processo para pontuar enquanto o lote roda. Retome com a mesma pasta. Na coleta original uma referência do BIRD ultrapassou o limite de tempo durante a execução concorrente. A pontuação parou e foi retomada com o mesmo limite sem novas gerações. Os resultados já salvos foram preservados. A concorrência pode afetar consultas próximas do limite.
