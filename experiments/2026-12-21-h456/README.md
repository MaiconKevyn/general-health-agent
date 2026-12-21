# H.4–H.6 · Três intervenções independentes sobre D.1

[Protocolo](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Rotas](routes.csv) · [Consumo](usage.csv) · [Projeção](projection.csv)

## O que mudou

Cada variante retoma C.3 com o vinculador de valores e a validação local de grafia de D.1. Cada pergunta recebeu uma resposta nova em cada variante. As comparações usam os mesmos [600 casos de desenvolvimento](../2026-12-21-samples/README.md). A D.1 é a rodada histórica, com séries locais no SIHRD9. O estudo inclui 514 perguntas respondíveis e 86 irrespondíveis.

- H.4 combina as evidências de D.1 com o perfil de colunas de E.1. No SIHRD9 funciona como repetição de E.1.
- H.5 escolhe a rota temporal com a pergunta e o DDL. Nas 251 ativações, as mesmas perguntas de H.2, o modelo informa o evento e as colunas temporais. Nas outras 349 perguntas, repete a solicitação de D.1. A verificação local procura os campos indicados no SQL. Ela não garante que o evento escolhido represente a convenção correta.
- H.6 pede uma descrição breve por coluna da resposta e verifica a quantidade de expressões externas antes da execução. O verificador não confere identidade, ordem ou significado das colunas e não reescreve a projeção.

As diferenças frente a H.1–H.3 incluem também a troca do plano de F.3 pelas instruções de C.3. Em SQLite, as três variantes voltaram a fornecer os candidatos de D.1. No SIHRD9, deixaram de fornecer o dicionário usado por F.6 e H.1–H.3. Os resultados não isolam cada uma dessas mudanças.

## Resultados nas mesmas 100 perguntas por conjunto

H.4 teve o maior saldo descritivo sobre D.1. Recuperou 31 respostas e perdeu 26. Em BIRD, H.5 e H.6 perderam seis e sete acertos líquidos. Nenhum dos 18 contrastes principais contra D.1 alcançou 5% após Holm. A amostra não estabelece equivalência entre as configurações.

EX nas respondíveis (N) inclui abstenções indevidas e falhas no denominador. F.6 só existe no SIHRD9. As taxas usam o avaliador de cada conjunto e não estabelecem equivalência semântica.

| Conjunto | N | D.1 | F.3 | F.6 | H.1 | H.2 | H.3 | H.4 | H.5 | H.6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51% | 60% | 80% | 82% | 87% | 86% | 54% | 50% | 54% |
| Spider | 100 | 79% | 76% | — | 73% | 72% | 73% | 80% | 81% | 78% |
| BIRD Mini-Dev | 100 | 55% | 48% | — | 44% | 50% | 44% | 54% | 49% | 48% |
| MIMIC-IV | 80 | 78,75% | 51,25% | — | 46,25% | 43,75% | 47,50% | 78,75% | 80,00% | 78,75% |
| eICU | 67 | 59,70% | 40,30% | — | 41,79% | 40,30% | 40,30% | 59,70% | 65,67% | 64,18% |
| MIMIC-III | 67 | 58,21% | 35,82% | — | 38,81% | 38,81% | 38,81% | 61,19% | 55,22% | 58,21% |

| Ganhos / perdas sobre D.1 | H.4 | H.5 | H.6 |
|---|---:|---:|---:|
| SIHRD9 | 6 / 3 | 4 / 5 | 9 / 6 |
| Spider | 1 / 0 | 2 / 0 | 1 / 2 |
| BIRD Mini-Dev | 10 / 11 | 2 / 8 | 1 / 8 |
| MIMIC-IV | 3 / 3 | 7 / 6 | 6 / 6 |
| eICU | 5 / 5 | 6 / 2 | 5 / 2 |
| MIMIC-III | 6 / 4 | 5 / 7 | 3 / 3 |

As somas abaixo servem à conferência. O teste estatístico é por conjunto. Em cada célula de recusas, o denominador é o conjunto das irrespondíveis. Os [contrastes completos](contrasts.csv) incluem também as variantes A–C nas bases SQLite, E e F no SIHRD9, as demais H e as trocas entre os três braços novos.

| Variante | Acertos / 514 | Execuções | Abstenções indevidas | Falhas | Recusas / 86 | Tentativas indevidas |
|---|---:|---:|---:|---:|---:|---:|
| D.1 | 327 | 496 | 10 | 8 | 67 | 19 |
| H.2 | 297 | 481 | 19 | 14 | 73 | 13 |
| H.3 | 294 | 478 | 25 | 11 | 71 | 15 |
| H.4 | 332 | 499 | 7 | 8 | 65 | 21 |
| H.5 | 325 | 493 | 8 | 13 | 69 | 17 |
| H.6 | 325 | 496 | 4 | 14 | 71 | 15 |

## O que explica as diferenças

**Prontuários.** Nas 214 respondíveis de MIMIC-IV, eICU e MIMIC-III, D.1 acertou 142, H.2 acertou 88 e H.3 acertou 91. H.4 acertou 144, com 14 ganhos e 12 perdas sobre D.1. H.5 acertou 145, com 18 ganhos e 15 perdas. H.6 também acertou 145, com 14 ganhos e 11 perdas. H.6 teve quatro recusas corretas a mais que D.1. Os dados favorecem investigar a base comum de D.1, mas não isolam a contribuição da recuperação de valores, do formato ou das instruções.

**Projeção.** Entre as 61 regressões de H.2 frente a D.1 nesses três esquemas, 38 consultas tinham mais expressões no SELECT externo do que a referência. Nesse recorte selecionado retrospectivamente, H.4 recuperou 35 acertos, H.5 recuperou 33 e H.6 recuperou 34. A largura declarada em H.6 coincidiu com a do SQL nas 525 respostas que propuseram consulta. As 75 demais foram abstenções. A verificação local de H.6 não rejeitou nenhum SQL nesta rodada. Recuperações ocorreram também nos braços sem a checagem.

**Tempo.** H.5 ganhou 19 e perdeu 16 nas respondíveis com planejamento temporal ativo. Nos casos sem ativação, ganhou sete e perdeu 12 mesmo repetindo a solicitação de D.1. Das duas abstenções por ambiguidade temporal, uma foi correta e outra indevida. Em BIRD, seis das oito perdas de H.5 ocorreram com a rota desligada. Em H.6, seis das oito perdas foram resultados divergentes e duas foram falhas de SQL. O contraste H.6 contra D.1 em BIRD teve p bilateral de 0,0391 e p ajustado de 0,7031.

**SIHRD9.** Os 54, 50 e 54 acertos das três variantes novas foram exatos no avaliador. H.2 havia obtido 76 exatos e 11 aceites com colunas adicionais. Frente a E.1, H.4 ganhou seis e perdeu sete. Nenhuma das três recuperou as 11 falhas comuns que motivaram H.1. O desempenho com dicionário externo não se repetiu sob as condições de D.1. Uma comparação futura poderia manter o gerador de D.1 fixo e acrescentar somente documentação autorizada.

## Custo e execução

As 1.800 gerações terminaram em 6 min 15 s com até 24 chamadas simultâneas. A estimativa conjunta foi US$ 1,0494 pelas tarifas históricas, sujeita ao cache. As medianas de latência são por chamada. O total não inclui processamento local.

| Variante | Chamadas | US$ estimados | Mediana | P95 |
|---|---:|---:|---:|---:|
| H.4 | 600 | 0,4190 | 3,75 s | 10,57 s |
| H.5 | 600 | 0,3217 | 4,17 s | 12,48 s |
| H.6 | 600 | 0,3087 | 3,78 s | 10,89 s |

Uma referência de BIRD ultrapassou o limite durante a pontuação concorrente. As três pontuações ausentes foram retomadas em série com a mesma função, os mesmos SQLs e o mesmo limite de 30 segundos. As três divergiram da referência. As outras 1.797 pontuações foram preservadas. Não houve novas chamadas. O limite excedido por uma consulta de H.5 no SIHRD9 permaneceu como falha.

## Como conferir as tabelas

Execute na raiz `python3 -S -m research.h456_tables`. O verificador usa arquivos públicos e a biblioteca padrão. Ele confere os hashes e reconstrói as tabelas sem banco ou API. Os pares seguem a ordem de cada amostra. `draft` identifica H.2r, a primeira etapa de H.3. Uma célula vazia de CM em controles antigos indica que não recalculamos esse escore. [Controles](controls.csv) alinha os resultados anteriores. [Pares](paired.csv) contém os 1.800 desfechos novos, sem perguntas, SQL ou planos. [Recibos](receipts.json) contém os hashes. Os arquivos privados permanecem em `runs/`.

## Como repetir a coleta

Use o ambiente de [H.2](../2026-12-21-h2/README.md), os artefatos privados de H.1 e do SIHRD9, os resultados originais de D.1 em SQLite e os mesmos bancos. Para reabrir a coleta original de H.3, use `d049730`, pois o manifesto histórico inclui a lista completa de módulos do agente.

Somente `generate` usa a API paga. O provedor recebe pergunta, esquema, relógio quando aplicável, candidatos categóricos filtrados de D.1 e, em H.4, o perfil estatístico. A filtragem não garante anonimização. Use apenas fontes autorizadas. Os registros de internação do SIHRD9 não alimentam o vinculador de valores. O perfil de H.4 usa os resumos congelados de E.1. O dicionário de F.6 e os rótulos de avaliação ficam fora das solicitações.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h456-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h1 "$PWD/runs/h1-luna-20261221" --out "$out")
python -m research.h456 prepare "${args[@]}"
python -m research.h456_controls --source "$src" --out "$out"
python -m research.h456 generate "${args[@]}" --workers 24
python -m research.h456 score "${args[@]}"
python -m research.h456_tables --export "$out"
```

Os resultados de uma nova coleta ficam em `$out/results/`. Retome a geração e a pontuação com os mesmos argumentos e a mesma pasta. Nesta rodada, a pontuação acompanhou a geração em outro processo com `score --follow`. A construção da tabela histórica foi local e independente da geração. O relógio e as referências ficaram congelados por conjunto. A execução usa até seis trabalhadores SQLite e uma fila DuckDB. A concorrência pode afetar consultas próximas do limite.

Para reproduzir apenas o diagnóstico de projeção da rodada publicada com as previsões privadas originais, execute o comando abaixo. O script confere os hashes e conta expressões no SELECT externo. Projeções com estrela ou análise inconclusiva não entram na contagem de excesso. As referências são utilizadas após a pontuação.

```bash
python -m research.h456_projection --out runs/h456-luna-20261221 --h2 runs/h2-luna-20261221
```
