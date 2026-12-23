# Ablação v2 · Segundo artigo

[Plano científico](../../../docs/plano-cientifico-paper-2.md) · [Matriz de 252 células](matrix.csv) · [Contrastes](contrasts.csv) · [Hashes do executor](runner.json) · [Código](../../../research/paper2.py) · [Testes](../../../tests/test_paper2.py)

A v2 mantém as [39 definições históricas](../v1/variants.csv) e acrescenta três controles de fonte. A [população](../v1/population.json) e a auditoria são as mesmas de R1. Cada condição tem um identificador, um componente, uma pergunta principal, um comparador e uma dependência de geração quando aplicável. A coluna `control` orienta a comparação local da célula. A coluna `reuse` identifica o rascunho consumido. Para o artigo, a direção dos efeitos segue `intervention` menos `control` em [contrasts.csv](contrasts.csv).

## Medição dos controles na amostra de desenvolvimento

A [coleta com Luna](luna-sample/README.md) usa as mesmas 600 perguntas de D.1, H.10 e H.14. Consulte as [métricas](luna-sample/metrics.csv), os [pares por pergunta de pesquisa](luna-sample/questions.csv) e as [comparações completas](luna-sample/contrasts.csv). O executor da amostra reutiliza os fatos e grafos congelados e paraleliza as chamadas ao provedor. Tem um protocolo próprio para preservar o pareamento com as medições históricas. A [rodada P9.1](luna-full/README.md) cobriu a população integral nas nove condições de RQ3 e RQ5. As [50.593 pontuações agregadas](luna-full/metrics.csv) e os [contrastes](luna-full/contrasts.csv) foram verificados em 23/12/2026. As demais ficam fora desta coleta.

## Quais variantes respondem a cada pergunta?

| Grupo | Comparações centrais | Extensões exploratórias da família |
|---|---|---|
| RQ1 · Esquema e valores | A, B, C.3, D.1 | B.1, B.2, C.1, C.2 |
| RQ2 · Perfil e relações | H.4 e D.1, F.4 e F.3 | E.1–E.5, F.1, F.2, F.5, H.1, H.2, H.5, H.9 |
| RQ3 · Origem das descrições | H.7, H.8, H.10, H.14 e os três controles abaixo | F.6 |
| RQ4 · Validação e revisão | G.1 e D.1, H.10, H.13, H.14, H.10 e H.14 sem documentação | H.3, H.6, H.11, H.12, H.15–H.19 |
| RQ5 · Transferência | D.1 e H.14 com e sem documentação | Reutiliza as previsões das perguntas anteriores |

Cada condição tem uma família de origem na matriz. Um mesmo braço pode responder a várias perguntas. O grupo `core` reúne os 16 braços distintos dos contrastes. O conjunto completo mantém os 26 exploratórios. O protocolo R1 continua sendo a referência para [hipóteses, limites e comparadores históricos](../v1/protocol.md).

## Intervenções de fonte

| Identificador | Remoção e hipótese | Comparador completo | Entrada e chamadas incrementais por pergunta |
|---|---|---|---|
| `h10_nodoc@1` | Retira definições externas antes da indexação. Mede a dependência documental na geração. | H.10 | Um novo rascunho sem documentação, uma chamada |
| `h14_nodoc@1` | Mantém a restrição durante seleção de conflitos, citações e revisão. Mede a dependência documental da cadeia completa. | H.14 | Mesmo SQL bruto de `h10_nodoc`, zero ou uma revisão |
| `h14_noind@1` | Retira descrições induzidas em todas as etapas. Mede se a indução acrescenta informação às fontes disponíveis. | H.14 | Rascunho H.10 interno sem indução e revisão opcional, uma ou duas chamadas |

As máscaras são aplicadas antes de construir o catálogo, o índice de busca e os fatos usados pela revisão. Os controles preservam esquema, valores candidatos, perfil observado, validação de literais e o mesmo grafo de relações por fotografia. O custo da indução compartilhada por banco é registrado em separado. Rodar apenas `h14_noind` dispensa a geração de descrições. Seu rascunho interno fica no diário como etapa e entra no custo do braço. Usar o rascunho completo nesse controle reintroduziria a fonte retirada.

A documentação abrange rótulos de colunas do Spider, descrições de campos do BIRD sem dicas por pergunta e o dicionário autorizado do SIHRD9. São fontes de qualidade e granularidade diferentes. O adaptador ainda verifica os arquivos originais. A remoção impede o uso das definições pelo gerador e pelo revisor. Tabelas públicas de vocabulário autorizadas no SIHRD9 continuam disponíveis como dados. A condição sem documentação mede autonomia sob esse acesso. A condição sem indução mantém relações observadas e o raciocínio do modelo.

Nos três EHR não há dicionário externo. Para RQ5, H.14 completa já representa a condição sem documentação. A v2 omite as seis células redundantes de H.10 e H.14 sem documentação. H.14 sem indução permanece informativa, agora sem ambas as fontes de descrições. H.7 nesses bancos repete D.1. H.4 no SIHRD9 repete E.1. As quatro repetições históricas ficam identificadas. F.6 permanece indisponível nos cinco conjuntos SQLite.

## Cobertura planejada

| Seleção por modelo e repetição | Condições | Células | Previsões aplicáveis |
|---|---:|---:|---:|
| R1 histórico | 39 | 234 | 254.050 |
| v2, grupo principal | 16 | 96 | 97.318 |
| v2, todas | 42 | 252 | 264.593 |

A matriz completa reserva 280.350 posições, das quais 15.757 são inaplicáveis. As 10.543 previsões adicionais em relação a R1 correspondem a duas remoções de documentação em 1.934 perguntas cada e uma remoção de indução em 6.675. Revisões condicionais, preparação de catálogo, rascunhos e reuso alteram a quantidade de chamadas. Os totais representam planejamento.

## Execução e retomada

Com o [ambiente do executor](../runner-r1.md#preparação-e-simulação), os comandos de planejamento independem dos bancos, da chave e de créditos. A opção `--group` aceita `core` ou RQ1 a RQ5. Cada grupo inclui os comparadores dos contrastes centrais e suas dependências. Para uma lista livre, use `--variants` com os IDs sem `@1`. Sem seleção, o executor inclui as 42 condições.

```bash
python -m research.paper2 plan
python -m research.paper2 plan --group core
python -m research.paper2 plan --group RQ3
python -m research.paper2 plan --variants h14 h14_nodoc h14_noind
```

Prepare as variáveis e o inventário na [auditoria privada](../README.md#verificação). Em seguida, no mesmo shell, execute a simulação local. A ação `check` verifica as seis partições integrais. O escopo `per-db` usa uma pergunta por banco.

```bash
set -e
umask 077
inputs=(--inventory "$folder/population/inventory.json" --source "$src" --db "$db")
python -m research.paper2 check "${inputs[@]}" --scope full
out=$(mktemp -d "$PWD/runs/paper2.XXXXXXXX")
python -m research.paper2 generate "${inputs[@]}" --scope per-db --out "$out"
python -m research.paper2 status --out "$out"
python -m research.paper2 score "${inputs[@]}" --out "$out"
python -m research.paper2 report --out "$out"
```

Repita o comando de geração com a mesma pasta e seleção para retomar. O diário privado `$out/journal.sqlite` registra tentativas, respostas, rascunhos, previsões, escores e verificações de integridade. Para reaproveitar requisições idênticas de uma geração v2 concluída, use `--reuse-from` com outro destino, mesma repetição, modelo, ambiente, protocolo e dados. A v2 usa o executor sequencial. P1 e os diários do piloto pertencem à revisão [0f0049c](https://github.com/MaiconKevyn/general-health-agent/tree/0f0049c). Para retomar diários antigos, use o commit da coleta.

O arquivo privado `$out/summary.json` separa métricas por célula, custos incrementais e com dependências, preparação e contrastes disponíveis. Em `contrasts`, EX e recusas têm ganhos, perdas, denominador e diferença em pontos percentuais. Denominador vazio produz `null`. O escopo `full` também separa desenvolvimento e complemento. A média entre bancos, os intervalos de confiança e a adjudicação independente pertencem à análise posterior.

A v2 verifica o [contrato v1](../v1/lock.json), a matriz e os hashes de implementação. O executor admite também a revisão de [0c1ee7b](https://github.com/MaiconKevyn/general-health-agent/commit/0c1ee7b) do indexador local de relatórios, registrada por hash. A verificação histórica estrita de v1 continua disponível no checkout original. Mudanças de fontes, prompts ou protocolo exigem outra revisão.

**Limite da simulação** — A simulação usa respostas sintéticas. Apenas `generate` com modelo real explícito e limite acumulado de tentativas abre o provedor. Qualquer coleta real exige registrar antes permissões, custo, modelo, commit, partição e repetição. Manter dados, perguntas, previsões e diários privados. Publicar somente derivados revisados em estudo próprio.
