# Ablação do General Health Agent

**[Protocolo ativo por componente](components/README.md)** · [Resultados e lacunas](components/matrix.csv) · [Interações](components/interactions.csv) · [Decisões](../../docs/plano-cientifico-paper-2.md)

Usamos uma passagem de Luna em 100 itens de cada um dos seis conjuntos, incluindo SIHRD9. O catálogo v2 define os contrastes. A matriz de componentes seleciona as comparações com evidência pareada e separa pendências de resultados exploratórios.

<details>
<summary>Histórico dos executores, variantes e protocolos integrais</summary>

**Segundo artigo** · [Plano científico](../../docs/plano-cientifico-paper-2.md) · [Protocolo v2](v2/README.md) · [Matriz de 42 condições](v2/matrix.csv) · [Contrastes de RQ1 a RQ5](v2/contrasts.csv)

A v2 incorpora três controles de fonte e preserva as 39 condições de R1. O comando `python -m research.paper2 plan --group core` mostra as 16 condições principais e `python -m research.paper2 plan` mostra a matriz completa. Abaixo estão o catálogo histórico e a auditoria de dados compartilhada.

A [H.20](h20/README.md) é uma extensão exploratória fora da matriz congelada. Testa hipóteses sobre filtros diretamente nos bancos a partir de H.14 sem documentação. O [diário do Paper 2](../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) registra as decisões sobre inclusão.

[H.21 com Luna](h21/README.md) · [Comparações com os braços anteriores](h21/contrasts.csv) · [Decisões do seletor](h21/paired.csv)

[Auditoria das hipóteses H.20](h20-audit/README.md) · [Classificação de 183 erros](h20-audit/inventory.csv) · [Cobertura e risco nos 514 pares respondíveis](h20-audit/coverage.csv)

[Controles de fonte com Luna em 600 perguntas](v2/luna-sample/README.md) · [Métricas por conjunto](v2/luna-sample/metrics.csv) · [Comparações pareadas](v2/luna-sample/contrasts.csv)

## Catálogo histórico v1

**[Executor R1](runner-r1.md) · simulação, retomada, reuso e pontuação.** O catálogo cobre A até H.19. A [matriz](v1/matrix.csv) mostra uma linha por variante e conjunto. Em `historical_luna` e `line` ficam o arquivo e a linha da primeira medição integral encontrada com Luna. A [série histórica](../README.md) preserva as demais medições, modelos, repetições e controles auxiliares.

[Definições em CSV](v1/variants.csv) · [Protocolo e análise proposta](v1/protocol.md) · [Versões e hashes](v1/lock.json) · [População auditada](v1/population.json)

## O que está pronto

| Partição do projeto | Bancos | Perguntas | Respondíveis | Irrespondíveis |
|---|---:|---:|---:|---:|
| Spider dev | 20 | 1.034 | 1.034 | 0 |
| BIRD Mini-Dev | 11 | 500 | 500 | 0 |
| EHRSQL 2024 MIMIC-IV | 1 | 1.163 | 931 | 232 |
| eICU | 1 | 1.792 | 1.204 | 588 |
| MIMIC-III | 1 | 1.786 | 1.198 | 588 |
| SIHRD9 v3.2 | 1 | 400 | 400 | 0 |
| **Total** | **35** | **6.675** | **5.267** | **1.408** |

As 39 variantes representam até 260.325 pares de pergunta e variante por modelo e repetição. O número de chamadas depende dos rascunhos compartilhados, da preparação de catálogos e dos gatilhos de revisão. A auditoria local repetiu a verificação da população e reproduziu o mesmo inventário. As 600 perguntas das amostras estão incluídas. As outras 6.075 também podem ter sido usadas no desenvolvimento. O Spider integral inclui um banco adicional em relação à amostra.

| Situação principal | Combinações | Próxima verificação |
|---|---:|---|
| Histórico integral com Luna | 53 | Conferir versão, alinhamento e dependências antes de considerar reuso |
| Série H em amostras | 110 | Retirar limites do executor em uma versão própria e preparar todos os bancos |
| Candidatos em SQLite | 40 | Igualar o conjunto de candidatos entre intervenção e controle |
| E.3 e E.5 em SQLite | 10 | Verificar vocabulário autorizado e registrar ativações |
| Variantes iniciais em DuckDB | 6 | Validar o dialeto no adaptador |
| G.1 com Luna | 6 | Adaptar e testar a revisão que usou Qwen |
| F.6 sem dicionário equivalente | 5 | Obter documentação autorizada ou declarar indisponibilidade |
| Repetições de controle | 4 | Registrar H.4 no SIHRD9 como E.1 e H.7 nos três esquemas clínicos SQLite como D.1 |
| **Total** | **234** | |

A tabela retrata a cobertura histórica na data do catálogo v1. O [executor R1](runner-r1.md#cobertura-e-comparabilidade) documenta as adaptações posteriores e as cinco células sem dicionário. Cada linha exibe a condição principal. As dependências do controle também se aplicam. As 53 medições pertencem a estudos anteriores, com gerações e avaliadores próprios. Uma célula sem referência integral pode ter resultados amostrais.

## Variantes e componentes

O nome abre o módulo principal na revisão congelada. O controle abre o protocolo histórico da variante da linha. A última coluna dá as chamadas adicionais por pergunta, excluindo preparação e retentativas. A entrada `raw` precede a validação local e `final` usa a saída validada. Um traço na entrada indica uma nova geração. Os limites de interpretação de cada intervenção estão na coluna `limite` das [definições](v1/variants.csv).

| Versão | Controle | Componente | Hipótese | Entrada | Chamadas |
|---|---|---|---|---|---:|
| [A@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/agent.py) | [Base](../../experiments/2026-12-19/README.md) | Esquema e pergunta com relógio quando disponível | Medir SQL ou recusa sem recuperar valores | — | 1 |
| [B@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/agent.py) | [A](../../experiments/2026-12-19/README.md) | Vinculação dinâmica de valores categóricos | Reduzir literais incompatíveis | — | 1 |
| [B.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/output.py) | [B](../../experiments/2026-12-19-b1/protocol.md) | Instruções sobre entidade e formato da resposta | Reduzir erros de granularidade e colunas extras | — | 1 |
| [B.2@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/planning.py) | [B.1](../../experiments/2026-12-19/README.md) | Plano estruturado e SQL na mesma geração | Melhorar alinhamento entre intenção e consulta | — | 1 |
| [C.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/projection.py) | [B.1](../../experiments/2026-12-19-c1/protocol.md) | Instruções de projeção dinâmica | Reduzir campos auxiliares na saída | — | 1 |
| [C.2@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/ranking.py) | [B.1](../../experiments/2026-12-19-c2/protocol.md) | Instruções de ranking e desempate | Distinguir primeiras linhas de níveis distintos | — | 1 |
| [C.3@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/combined.py) | [B.1](../../experiments/2026-12-19-c3/protocol.md) | Projeção e ranking em conjunto | Testar interação entre os dois fatores | — | 1 |
| [D.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/grounding.py) | [C.3](../../experiments/2026-12-19-d1/protocol.md) | Validar grafia do literal na coluna | Recuperar diferenças de caixa sem regenerar | c3.raw | 0 |
| [E.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/discovery.py) | [D.1](../../experiments/2026-12-20-discovery/protocol.md) | Perfil de preenchimento e cardinalidade | Reconhecer padrões de representação | — | 1 |
| [E.2@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/discovery.py) | [D.1](../../experiments/2026-12-20-discovery/protocol.md) | Chaves e relacionamentos candidatos | Reduzir vínculos inadequados | — | 1 |
| [E.3@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/discovery.py) | [D.1](../../experiments/2026-12-20-discovery/protocol.md) | Busca aproximada de códigos e texto | Recuperar variantes de vocabulário | — | 1 |
| [E.4@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/discovery.py) | [D.1](../../experiments/2026-12-20-discovery/protocol.md) | Faixas e ordem temporal entre colunas | Distinguir papéis de datas | — | 1 |
| [E.5@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/discovery.py) | [D.1](../../experiments/2026-12-20-discovery/protocol.md) | Combinação dos quatro blocos de E | Testar complementaridade | — | 1 |
| [F.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/contrasts.py) | [E.1](../../experiments/2026-12-20-inference/protocol.md) | Perfis condicionais entre campos | Revelar dependências úteis | — | 1 |
| [F.2@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/inference.py) | [E.1](../../experiments/2026-12-20-inference/protocol.md) | Contrastes e interpretações alternativas | Reconhecer ambiguidade | — | 1 |
| [F.3@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/inference.py) | [E.1](../../experiments/2026-12-20-inference/protocol.md) | Plano analítico de seis campos seguido de SQL | Evitar medidas e dimensões omitidas | — | 1 |
| [F.4@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/semantics.py) | [F.3](../../experiments/2026-12-21-semantics/protocol.md) | Cobertura e multiplicação em junções | Reduzir distorções ao combinar relações | — | 1 |
| [F.5@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/semantics.py) | [F.3](../../experiments/2026-12-21-semantics/protocol.md) | Ausência e escala e possíveis unidades | Distinguir códigos de medidas | — | 1 |
| [F.6@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/documentation.py) | [F.3](../../experiments/2026-12-21-semantics/protocol.md) | Definições externas recuperadas | Resolver convenções não explícitas no banco | — | 1 |
| [G.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/g1.py) | [D.1](../../experiments/2026-12-20-g1/protocol.md) | EXPLAIN e uma autocorreção em erro de compilação | Recuperar erros de resolução | c3.raw | 0–1 |
| [H.1@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/temporal.py) | [F.3 ou F.6¹](../../experiments/2026-12-21-h1/protocol.md) | Plano temporal em todas as perguntas | Distinguir eventos e janelas | — | 1 |
| [H.2@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/conditional.py) | [H.1](../../experiments/2026-12-21-h2/protocol.md) | Plano temporal apenas com datas concorrentes | Evitar interferência em outras perguntas | — | 1 |
| [H.3@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/linking/coverage.py) | [H.2](../../experiments/2026-12-21-h3/protocol.md) | Sondar cobertura e revisar junções com alerta | Evitar perdas e multiplicações | h2.raw | 0–1 |
| [H.4@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/d1_variants.py) | [D.1](../../experiments/2026-12-21-h456/protocol.md) | Perfil E.1 junto aos candidatos de D.1 | Isolar informação de perfil no contexto de D.1 | — | 1 |
| [H.5@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/d1_variants.py) | [D.1](../../experiments/2026-12-21-h456/protocol.md) | Planejamento temporal condicional sobre C.3 | Reduzir erros temporais preservando candidatos | — | 1 |
| [H.6@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/d1_variants.py) | [D.1](../../experiments/2026-12-21-h456/protocol.md) | Declarar campos e verificar largura | Reduzir número errado de colunas | — | 1 |
| [H.7@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/dictionaries.py) | [D.1](../../experiments/2026-12-21-h78/protocol.md) | Recuperar metadados externos com D.1 | Medir informação documental | — | 1 |
| [H.8@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/dictionaries.py) | [D.1](../../experiments/2026-12-21-h78/protocol.md) | Recuperar descrições induzidas por esquema | Testar metadados sem dicionário humano | — | 1 |
| [H.9@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h9.py) | [D.1](../../experiments/2026-12-21-h9/protocol.md) | Propor sondagens locais antes do SQL | Obter evidência sobre granularidade e tempo | — | 2 |
| [H.10@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h10.py) | [D.1](../../experiments/2026-12-21-h10/protocol.md) | Catálogo persistente com proveniência | Combinar descrições com padrões e tipos | — | 1 |
| [H.11@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h11.py) | [H.10](../../experiments/2026-12-21-h11/protocol.md) | Revisão semântica ampla com citação | Corrigir contradições inclusive recusas | h10.raw | 1 |
| [H.12@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h12.py) | [H.10](../../experiments/2026-12-21-h12/protocol.md) | Revisão seletiva com estrutura e projeção protegidas | Corrigir predicados evitando regressões | h10.raw | 0–1 |
| [H.13@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h13.py) | [H.12](../../experiments/2026-12-21-h13/protocol.md) | Disputa de campos em predicados | Reduzir revisões sem perder correções | h10.raw | 0–1 |
| [H.14@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h14.py) | [H.13](../../experiments/2026-12-21-h14/protocol.md) | Relações semânticas entre colunas | Escolher campos por dependência e ordem observada | h10.raw | 0–1 |
| [H.15@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h15.py) | [H.14](../../experiments/2026-12-21-h15/protocol.md) | Revisão de agregações e junções e granularidade | Corrigir unidade de contagem | h14.final | 0–1 |
| [H.16@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h16.py) | [H.14](../../experiments/2026-12-21-h16/protocol.md) | Perfil de cardinalidade e plano de granularidade com revisão | Evitar multiplicação e granularidade incorreta | — | 1–2 |
| [H.17@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h17.py) | [H.14](../../experiments/2026-12-21-h17/protocol.md) | Cardinalidade e SQL direto com revisão | Medir perfil sem plano explícito | — | 1–2 |
| [H.18@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h18.py) | [H.14](../../experiments/2026-12-21-h18/protocol.md) | Sondagem após SQL com revisão seletiva | Detectar repetição efetiva no grupo | h14.final | 0–1 |
| [H.19@1](https://github.com/MaiconKevyn/general-health-agent/blob/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727/healthbench/h19.py) | [H.14](../../experiments/2026-12-21-h19/protocol.md) | Revisão dos papéis esperados na saída | Recuperar medida ou retirar campo ou trocar representação | h14.final | 0–1 |

¹ H.1 usa F.6 no SIHRD9 e F.3 nos demais. C.3r e H.2r denotam repetições. A matriz distingue controle e entrada. Por exemplo, H.14 é comparada a H.13 e ambas recebem o mesmo rascunho H.10. H.15, H.18 e H.19 recebem a mesma saída final H.14 em paralelo.

Para atribuir efeitos a componentes, priorize contrastes que conservam as demais decisões. B.1, C.1, C.2 e C.3 formam um desenho fatorial de projeção e ranking. D.1 testa a grafia sobre o próprio C.3. H.10 contra D.1 avalia várias mudanças juntas. O [protocolo](v1/protocol.md) distingue os contrastes prioritários propostos das análises exploratórias e descreve como contabilizar perdas, recusas e custo.

## Verificação

Na raiz do repositório, confira sem bancos ou API as definições, os hashes de protocolo e a reconstrução da matriz. O segundo comando também exige histórico Git completo e a cópia de trabalho congelada.

```bash
python3 -S -m research.ablation_plan
python3 -S -m research.ablation_plan --git --checkout
```

A versão `h14@1`, por exemplo, identifica a definição de H.14 neste plano. O [arquivo de versões](v1/lock.json) registra o commit do primeiro estudo, o protocolo, o módulo e o hash da definição com suas dependências. A revisão comum [f8ff6b3](https://github.com/MaiconKevyn/general-health-agent/tree/f8ff6b3c9482f8dfe83c89b4d98b2504b46ca727) fixa o código anterior ao catálogo. O verificador compara cada módulo principal com o do primeiro estudo. Para reproduzir as dependências históricas de cada estudo, consulte o respectivo commit e protocolo. Para recuperar o plano v1 após atualizações, crie uma cópia separada e execute os comandos nela.

```bash
rev=$(git log --diff-filter=A -1 --format=%H -- experiments/ablation/v1/lock.json)
git worktree add --detach ../gha-ablation-v1 "$rev"
```

A auditoria privada requer os [dados preparados](../../README.md), a [transferência](../2026-12-19-transfer/README.md), a [fonte e o banco SIHRD9](../2026-12-20-sihrd9/README.md) e o ambiente de cada projeto. Ajuste os caminhos locais. Use a instalação de `requirements-d1.txt` com DuckDB 1.5.5 e PyYAML 6.0.3. O comando externo confere as 400 referências. O agente generalista não recebe os exemplos do especialista. O diretório de saída deve ser novo.

```bash
set -e
umask 077
source .venv/bin/activate
mkdir -p runs
folder=$(mktemp -d "$PWD/runs/ablation-v1.XXXXXXXX")
src="$PWD/../../text-to-sql-chatbot"
db="$PWD/../../databases/sihrd9.duckdb"
(cd "$src" && unset PYTHONPATH && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$folder/sih.log"
python -m research.ablation_population --source "$src" --db "$db" --sih-log "$folder/sih.log" --out "$folder/population"
python -S -m research.ablation_plan --git --inventory "$folder/population/inventory.json"
python -m research.paper2 check --scope full --inventory "$folder/population/inventory.json" --source "$src" --db "$db"
```

O inventário compara hashes dos dados, da ordem dos casos e das evidências de auditoria, inclusive do log externo. Investigue qualquer diferença antes da coleta. Mantenha os arquivos de avaliação, perguntas, logs e previsões em `runs/`. A auditoria não chama modelos.

## Como evoluir

Preserve a pasta v1 e os verificadores desta revisão. Para alterar uma intervenção, registre uma nova versão com o delta, a hipótese, os controles, entradas, limites, código, testes e hashes. Antes de coletar, congele também o executor e os avaliadores, valide retomada e isolamento dos gabaritos nos dois dialetos e registre o orçamento. Ao concluir cada lote, siga o [guia de registro](../../docs/guia-experimentos-cbms.md#registro-de-experimentos).

</details>
