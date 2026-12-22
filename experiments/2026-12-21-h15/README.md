# H.15 | Revisão de agregações, granularidade e junções

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Comparações](contrasts.csv) · [Pares](paired.csv) · [Opções](options.csv) · [Ativação](routes.csv) · [Decisões](decisions.csv) · [Intervenções](issues.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

**A revisão adicional preservou as 600 respostas da H.14.** As duas variantes tiveram 353 acertos em 514 respondíveis (68,68%) e 68 recusas corretas em 86 irrespondíveis. As 453 chamadas adicionais de GPT-6 Luna custaram cerca de US$ 0,1754. Para essa amostra, manter a [H.14](../2026-12-21-h14/README.md) evita o custo adicional sem perder acertos.

## O que mudou

Partimos dos 600 SQLs ou abstenções da H.14 antes da validação de grafia. Verificamos os hashes dos bancos, seleção, grafos, catálogos e previsões. Usamos o mesmo relógio e os avaliadores históricos. As respostas da H.14 foram reutilizadas. As revisões da H.15 foram novas. Reaplicamos a validação de grafia e pontuamos os 600 casos, inclusive os dispensados da revisão.

O [gerador de alternativas](../../healthbench/linking/structural.py) percorre os blocos SELECT, começando pelos internos, e ignora blocos com funções de janela. Ele oferece até cinco edições por família, preserva nomes de saída explícitos e aceita uma alternativa somente se a nova análise do SQL produzir a árvore editada. Essa verificação sintática não garante execução válida nem preservação de sentido.

| Família | Exemplos de intervenção | Perguntas com opção | Opções | Escolhidas |
|---|---|---:|---:|---:|
| Agregação | Trocar SUM por AVG ou contar valores não nulos | 210 | 698 | 0 |
| Granularidade | Contar entidades distintas, mudar DISTINCT ou ajustar GROUP BY | 354 | 689 | 0 |
| Junção | Alternar INNER e LEFT ou trocar uma igualdade por vínculo do grafo | 303 | 470 | 0 |

As 1.857 alternativas cobriram 453 perguntas, das quais 283 tinham mais de uma família. As opções de junção mantêm as mesmas tabelas. A H.15 não constrói novas cadeias de junções nem combina várias edições. O [revisor](../../healthbench/h15.py) recebe as opções numeradas, o SQL, o esquema e o contexto pertinente. Exigimos uma evidência literal na pergunta para alterar a consulta. A pertinência dessa evidência depende do julgamento do Luna.

Em todas as revisões o modelo escolheu zero. Houve 452 respostas válidas de preservação e uma resposta com citação indevida para a escolha zero. O agente manteve a consulta nesse caso. Das 147 dispensas, 82 eram abstenções, 64 não tinham opção e uma tinha SQL não analisável. A comparação privada também confirmou igualdade do SQL final nos 600 pares.

## Resultado por conjunto

Cada amostra tem 100 perguntas. EX considera todas as respondíveis, inclusive falhas e recusas indevidas. Ganhos e perdas são pareados frente à H.14.

| Conjunto | D.1 | H.10 | H.13 | H.14 | H.15 | EX H.15 | Ganhos / perdas | Revisões adicionais |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 51 | 64 | 69 | 71 | 71/100 | 71,00% | 0 / 0 | 97 |
| Spider | 79 | 80 | 80 | 80 | 80/100 | 80,00% | 0 / 0 | 69 |
| BIRD Mini-Dev | 55 | 54 | 54 | 54 | 54/100 | 54,00% | 0 / 0 | 85 |
| EHRSQL 2024 · MIMIC-IV | 63 | 64 | 64 | 64 | 64/80 | 80,00% | 0 / 0 | 75 |
| EHRSQL · eICU | 40 | 42 | 42 | 42 | 42/67 | 62,69% | 0 / 0 | 64 |
| EHRSQL · MIMIC-III | 39 | 42 | 42 | 42 | 42/67 | 62,69% | 0 / 0 | 63 |
| **Total** | **327** | **346** | **351** | **353** | **353/514** | **68,68%** | **0 / 0** | **453** |

Nas respondíveis houve 494 execuções, 14 recusas indevidas, seis falhas e 36,85% de CM-DAVINT médio. Nas irrespondíveis houve 18 tentativas. O SIHRD9 teve 70 acertos exatos e um com colunas extras, incluindo quatro acertos nas 11 falhas iniciais da série F. Os três conjuntos EHRSQL mantiveram 148/214. Os testes bilaterais exatos de McNemar sem pares discordantes deram p = 1 nos seis conjuntos, também após Holm. A igualdade observada não comprova equivalência em novas amostras.

Os 151 contrastes por conjunto incluem os controles disponíveis. A H.15 repete os ganhos históricos da H.14. Frente a H.12 e H.13 separadamente, houve dois ganhos e nenhuma perda em cada comparação. Frente a H.10, sete ganhos sem perdas. Frente a D.1, 49 ganhos e 23 perdas em EX, três ganhos e duas perdas em recusas corretas. Frente a H.11, 21 ganhos e cinco perdas em EX, com seis recusas corretas a menos. Essas diferenças não são atribuíveis à revisão estrutural.

## Custo

A latência por revisão teve mediana de 1,81 s e percentil 95 de 3,41 s. Pelos tokens registrados e tarifas históricas, a geração H.10 e a revisão H.14 somaram US$ 0,3760. A H.15 adicionou US$ 0,1754, levando a estimativa acumulada a US$ 0,5514 (+46,6%). A geração anterior foi reaproveitada. O custo exclui o preparo do catálogo e o processamento local.

## Diagnóstico posterior com referência

Após fechar as previsões e o resultado primário, executamos todas as opções congeladas das 161 perguntas respondíveis que a H.14 errou. O [replay local](../../research/h15_diagnosis.py) nunca alimentou a revisão. Ele usa as referências para verificar coincidências e não estima o desempenho de um seletor real. Os [dados agregados](diagnosis.csv) contam uma pergunta apenas uma vez mesmo quando várias alternativas coincidem.

| Conjunto | Erros | Com opção | Alternativas testadas | Perguntas com alguma coincidência |
|---|---:|---:|---:|---:|
| SIHRD9 | 29 | 28 | 155 | 0 |
| Spider | 20 | 16 | 80 | 7 |
| BIRD Mini-Dev | 46 | 37 | 146 | 2 |
| MIMIC-IV | 16 | 13 | 66 | 2 |
| eICU | 25 | 17 | 68 | 1 |
| MIMIC-III | 25 | 23 | 110 | 0 |
| **Total** | **161** | **134** | **625** | **12** |

Das 625 alternativas, 18 falharam na execução e 16 coincidiram com a referência em 12 perguntas. Cada família cobriu quatro dessas perguntas. Em um caso, quatro funções de agregação diferentes produziram um resultado aceito. Assim, a concordância no banco atual pode ocultar diferenças semânticas. Os 12 casos continuam como erros do agente. O replay restringiu-se aos erros e não mede regressões que poderiam surgir se o seletor fosse mais permissivo.

Em 27 erros não havia alternativa. Outros 122 tinham opções, mas nenhuma coincidiu. Nos três esquemas EHRSQL, só três de 66 erros tiveram qualquer coincidência. A hipótese para uma próxima ablação é verificar a unidade de observação e o efeito de cada junção sobre a multiplicidade antes de formular o SQL. A evidência atual é limitada a uma rodada e a amostras de desenvolvimento reutilizadas.

## Conferência e reprodução

O verificador `python3 -S -m research.h15_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6, H.10 e H.14. Somente `generate` usa a API paga neste fluxo com os rascunhos congelados. São enviados a pergunta, o esquema, o SQL inicial dos casos ativos, o dialeto, o relógio quando disponível, além das alternativas e entradas recuperadas com seus tipos de evidência e o perfil relacional selecionado. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h15-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --h14 "$PWD/runs/h14-luna-20261221" --out "$out")
python -m research.h15 prepare "${args[@]}"
python -m research.h15 generate "${args[@]}"
python -m research.h15 score "${args[@]}"
python -m research.h15_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.

Para conferir o diagnóstico local depois da medição, use o diretório privado da rodada original e os mesmos argumentos de caminhos. O programa confere os hashes dos pares públicos e das alternativas privadas antes do replay. O agregado é salvo separadamente em `$out/diagnosis/diagnosis.csv`.

```bash
python -m research.h15_diagnosis "${args[@]}"
cmp "$out/diagnosis/diagnosis.csv" experiments/2026-12-21-h15/diagnosis.csv
```
