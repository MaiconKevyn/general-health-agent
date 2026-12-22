# H.19 | Validação semântica da resposta esperada

[Protocolo](protocol.md) · [Comparação agregada](overall.csv) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Rotas](routes.csv) · [Opções](options.csv) · [Decisões](decisions.csv) · [Edições](issues.csv) · [Consumo](usage.csv) · [Hashes](receipts.json) · [Diagnóstico posterior](diagnosis.csv)

**A H.19 manteve os 353 acertos da H.14 e não recuperou nenhum de seus 161 erros.** Duas edições em 600 perguntas, ambas de remoção de campo, mantiveram os desfechos. A H.14 permanece a referência de menor custo entre as três variantes empatadas na liderança de EX.

## O que foi medido

Reutilizamos as 600 respostas do GPT-6 Luna da [H.14](../2026-12-21-h14/README.md) após validação local da grafia de literais. A [H.19](../../healthbench/h19.py) examina as colunas da resposta. A H.6 verificava a largura e a H.14 revisava predicados. Essa comparação isola a revisão adicional, sem nova geração da base. A H.15 e a H.18 também revisaram as saídas da H.14. H.16 e H.17 usaram novas gerações.

A [análise local](../../healthbench/linking/answer.py) segue aliases e CTEs, identifica medidas de ordenação e consulta o esquema para encontrar representações alternativas. Os nomes de campos sugerem papéis, sem provar seu significado. A revisão vê a origem das expressões e definições documentadas ou confirmadas disponíveis. Não há regras por benchmark. O agente preserva abstenções, projeções com estrela ou DISTINCT externo e casos com referências posicionais protegidas.

O Luna declara os papéis solicitados na ordem esperada e compara a projeção final com a pergunta. Pode manter a consulta ou escolher uma de até seis opções locais. Elas permitem recuperar uma medida, retirar um campo ou substituir uma representação na mesma fonte. A medida pode atravessar uma CTE de ranking de uso único. As edições preservam os filtros, junções, agrupamentos e ordenação da árvore. Isso não prova que a interpretação é correta. A validação confere a escolha, citação literal, tipo de conflito, largura e papel da medida adicionada. A resposta do modelo não contém SQL livre.

## Resultados em 100 perguntas por conjunto

EX inclui as falhas e recusas indevidas no denominador das respondíveis. A tabela mostra acertos. SIHRD9 usa DuckDB e os demais usam SQLite. Em cada linha, a H.19 teve zero ganhos e zero perdas contra a H.14.

| Conjunto | Respondíveis | D.1 | H.14 e H.15 | H.16 | H.17 | H.18 | H.19 | EX H.19 | Revisões |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 71 | 72 | 72 | 70 | 71 | 71,00% | 56 |
| Spider | 100 | 79 | 80 | 78 | 79 | 80 | 80 | 80,00% | 48 |
| BIRD Mini-Dev | 100 | 55 | 54 | 52 | 49 | 54 | 54 | 54,00% | 43 |
| EHRSQL 2024 · MIMIC-IV | 80 | 63 | 64 | 57 | 63 | 64 | 64 | 80,00% | 23 |
| EHRSQL · eICU | 67 | 40 | 42 | 42 | 42 | 42 | 42 | 62,69% | 10 |
| EHRSQL · MIMIC-III | 67 | 39 | 42 | 39 | 36 | 42 | 42 | 62,69% | 17 |
| **Total** | **514** | **327** | **353** | **340** | **341** | **352** | **353** | **68,68%** | **197** |

A H.19 ganhou 49 e perdeu 23 contra D.1, ganhou 36 e perdeu 23 contra H.16, ganhou 32 e perdeu 20 contra H.17 e ganhou um sem perder contra H.18. Essas diferenças já estavam presentes na H.14. Há 175 contrastes por conjunto e 23 séries completas, incluindo o rascunho H.2r. Os seis testes primários de McNemar bilateral exato contra a H.14 tiveram p ajustado por Holm igual a 1, sem pares discordantes. Isso não demonstra equivalência. Os outros contrastes são descritivos.

Foram 494 execuções, 14 recusas indevidas e seis falhas nas 514 respondíveis. CM-DAVINT médio de 36,85%. No SIHRD9 houve 70 resultados exatos e um aceito com colunas extras. Nas irrespondíveis foram 68 recusas corretas em 86 e 18 tentativas. EX e CM não comprovam equivalência semântica.

## Cobertura e custo

Das 403 decisões locais, 82 preservaram abstenções, 288 ficaram sem edição elegível, 32 foram protegidas e uma ficou sem análise sintática. Das 197 chamadas, 192 mantiveram a consulta, três escolhas de preservação tinham citação incompatível e duas removeram colunas. No SIHRD9, remover um código manteve o erro. No MIMIC-IV, retirar o instante do evento manteve uma tentativa em pergunta irrespondível. Nenhuma inclusão ou troca foi selecionada.

As 197 chamadas tiveram mediana de 2,21 s e percentil 95 de 4,91 s. Pelos tokens e tarifas históricas, estimamos US$ 0,07056 adicionais e US$ 0,44661 com o custo anterior da H.14 de US$ 0,37605. Excluímos preparo de catálogo e processamento local. A estimativa não é uma fatura.

## Diagnóstico posterior

As revisões cobriram 119 acertos, 76 erros da H.14 e duas tentativas em irrespondíveis. Entre as 27 divergências de saída da [auditoria anterior](../2026-12-21-h14-errors/README.md), houve alternativas em 22, sendo 12 de formato e dez de representação.

O [diagnóstico local](../../research/h19_diagnosis.py) executou as 180 alternativas disponíveis nos 76 erros cobertos. Sete falharam em três perguntas que já apresentavam falha de execução na H.14. Dez alternativas coincidiram com a referência em dez perguntas. As quatro inclusões de medida vieram do SIHRD9, as quatro remoções de campo do MIMIC-IV e as duas trocas de rótulo do MIMIC-III. Nas dez, o Luna escolheu manter a saída inicial. Nos outros 17 erros de saída, cinco não tiveram opção e 12 tiveram opções sem coincidência. Assim, a seleção e a cobertura limitam esta revisão.

Somente o diagnóstico posterior usou a referência para identificar essas opções. Escolher as dez retrospectivamente e manter todos os acertos daria 363/514 (70,62%), um limite otimista nesta amostra. A medição continua em 353/514. A coincidência não distingue uma correção semântica de uma convenção de apresentação. Perguntas relacionadas e reutilizadas para desenvolver a técnica limitam conclusões sobre transferência.

Uma próxima ablação pode inferir os campos pedidos antes de mostrar o SQL ao revisor e comparar opções em ordem aleatória, preservando a consulta inicial em empates. É necessário medir perdas nos acertos atuais e confirmar o resultado em famílias inéditas.

## Conferência e reprodução

`python3 -S -m research.h19_tables` recompõe as tabelas principais a partir dos pares e confere os hashes com a biblioteca padrão. Essa conferência não executa consultas. O diagnóstico posterior tem comando separado para a rodada original completa.

Para uma nova rodada, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os artefatos privados de D.1, F.6, H.10 e H.14. O comando `prepare` audita, confere os artefatos e gera alternativas locais. Somente `generate` chama a API. A pergunta, o esquema, o SQL da H.14, o dialeto, as origens das expressões, definições autorizadas e descrições das alternativas podem sair do computador. A revisão não recebe linhas de resultados nem referências. Use dados autorizados e armazenamento privado. Os filtros não asseguram anonimização.
```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h19-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --h14 "$PWD/runs/h14-luna-20261221" --out "$out")
python -m research.h19 prepare "${args[@]}"
python -m research.h19 generate "${args[@]}"
python -m research.h19 score "${args[@]}"
python -m research.h19_tables --export "$out"
```

Retome com as mesmas opções e pasta. As decisões são salvas por pergunta. No lote original, após a exportação e conferência dos pares, usamos `python -m research.h19_diagnosis "${args[@]}"`. O diagnóstico exige os pares originais e grava o resumo em `$out/diagnosis/diagnosis.csv`. Nas repetições, latências, limites de execução e respostas do modelo podem variar.
