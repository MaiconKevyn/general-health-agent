# Perfil condicional, ambiguidade e planejamento no SIHRD9

[Protocolo anterior à coleta](protocol.md) · [Resultados por nível](metrics.csv) · [Comparações pareadas](contrasts.csv) · [Desfechos sem texto](paired.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

## Resultados observados

**F.3 obteve um resultado aceito a mais que E.1 e 12 acertos exatos a menos.** O avaliador v3.2 permite colunas adicionais. Isso ocorreu em 17 acertos de F.3 e em quatro de E.1. O modo exato mantém as normalizações da referência, mas exige a mesma quantidade de colunas. O CM compara componentes dos SQLs. Esses desfechos não estabelecem equivalência semântica.

| Variante | Aceitos | Taxa | Exatos | CM | Fácil | Médio | Difícil | Muito difícil | US$ est. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D.1 | 252 | 63,00% | 250 | 40,43% | 86 | 58 | 52 | 56 | 0,2349 |
| E.1 | 267 | 66,75% | **263** | 41,29% | 86 | 64 | 60 | 57 | 0,3776 |
| F.1 | 257 | 64,25% | 253 | 41,50% | 86 | 58 | 52 | 61 | 0,4201 |
| F.2 | 254 | 63,50% | 249 | 40,68% | 82 | 58 | 57 | 57 | 0,5098 |
| F.3 | **268** | **67,00%** | 251 | **43,95%** | 85 | 63 | 58 | 62 | 0,3916 |

Há 100 perguntas por nível. Os ganhos e as perdas abaixo comparam as mesmas 400 perguntas. O ajuste de Holm cobre os seis testes exatos bilaterais de McNemar. Nenhum contraste de aceitação atingiu 5% após ajuste. Para F.3 contra D.1 o p bruto foi 0,0226. Apenas uma geração por condição, perguntas relacionadas e possíveis mudanças do provedor entre rodadas limitam a interpretação.

| Variante | Ganhos / perdas vs. D.1 | Δ p.p. | p ajustado | Ganhos / perdas vs. E.1 | Δ p.p. | p ajustado |
|---|---:|---:|---:|---:|---:|---:|
| F.1 | 30 / 25 | +1,25 | 1,000 | 16 / 26 | −2,50 | 0,657 |
| F.2 | 22 / 20 | +0,50 | 1,000 | 14 / 27 | −3,25 | 0,298 |
| F.3 | 30 / 14 | +4,00 | 0,136 | 22 / 21 | +0,25 | 1,000 |

**Falhas anteriores.** Das 98 perguntas em que D.1 e E.1–E.5 erraram, F.1 acertou três, F.2 uma e F.3 dez (seis exatas). Uma pergunta foi recuperada por duas variantes. Ao todo, 13 tiveram algum acerto e 85 continuaram sem acerto. A seleção pelo erro anterior não permite medir regressões nesse recorte. No conjunto completo, F.3 perdeu 21 acertos de E.1. Na triagem qualitativa local anterior, os dez acertos de F.3 ficaram entre os 19 casos classificados como projeção, ranking ou empates. Nenhuma variante recuperou algum dos 37 casos classificados como data do evento. Esses rótulos exploratórios não foram adjudicados independentemente e não integram o material público por pergunta.

**Esclarecimentos.** F.2 indicou uma alternativa em 369 respostas e sugeriu esclarecimento em 120. Nesse último grupo gerou 119 SQLs e houve 55 aceites em 120 (45,83%). Sem esclarecimento foram 199 em 280 (71,07%). A diferença é descritiva. A seleção depende da própria geração e não há avaliação de diálogo. Um bloqueio automático desses casos também suprimiria 55 acertos.

**Execução e custo.** As 1.200 respostas tiveram IDs distintos, sem erro de formato. A coleta em lote levou 462,92 s. A estimativa histórica das novas gerações soma US$ 1,3216, sem os dois controles. A mediana de geração de F.1, F.2 e F.3 foi de 4,88, 8,86 e 5,43 s, respectivamente. Os 1.181 resultados executados incluem 43 reutilizações locais de SQL idêntico por pergunta. Foram 753 acertos exatos, 26 com colunas adicionais e 402 divergências. As seis recusas, dois estouros de tempo, uma falha de memória e dez outras falhas permaneceram no denominador. Nenhuma previsão mudou na validação de grafia. Outro experimento local usava a máquina durante a coleta. A latência e as falhas por limites de recursos podem variar entre execuções.

## O que foi avaliado

Os três braços recebem a mesma pergunta, o mesmo esquema, candidatos e perfil estatístico de [E.1](../2026-12-20-discovery/README.md). Cada um testa uma intervenção separada. Cada resposta usa apenas uma chamada ao GPT-6 Luna. A validação local de grafia é a de D.1. Os controles são históricos e foram conferidos por pergunta. O estudo reutiliza as 400 perguntas respondíveis de desenvolvimento. Não houve otimização no lote em andamento.

- **F.1** acrescenta um perfil multivariado ao contexto de E.1. Para cada medida numérica e agrupador elegíveis na mesma tabela, estima a fração da variância explicada pelas médias dos grupos. Prioriza nomes com termos em comum e, depois, a associação observada. Sem termo em comum, o limiar de variância explicada é 0,10. Envia até dez pares, com proporções e quantis aproximados de 5%, 50% e 95% por grupo. Os rótulos ficam ocultos e grupos com menos de 20 observações ficam de fora. O formato de resposta e as instruções são os de E.1.
- **F.2** compara datas pelo desacordo no ano, no mês civil e no dia. Para pares numéricos com nomes relacionados, compara as frações em que só uma coluna ou ambas são positivas. Envia até 24 contrastes na ordem de descoberta. Solicita interpretação, alternativa, eventual esclarecimento e SQL. Se houver SQL, ele é avaliado mesmo quando o modelo sugere uma pergunta. Não há resposta simulada, reparo ou segunda chamada. Um pedido de esclarecimento sem SQL conta como abstenção indevida.
- **F.3** recebe exatamente os contextos congelados de E.1. Substitui as instruções de projeção e ranking por um plano que informa granularidade, dimensões, medidas, filtros, ordenação, desempate e colunas visíveis. O modelo escreve o plano e o SQL na mesma resposta estruturada. Ele é instruído a verificar a projeção. Não há um verificador semântico externo do plano. A mudança conjunta de formato e instruções impede atribuir isoladamente o efeito observado ao planejamento.

O [perfilador](../../healthbench/linking/contrasts.py) lê até as primeiras 20 mil linhas disponíveis por tabela. Considera até oito datas declaradas e 48 campos numéricos por tabela. Exclui chaves primárias e nomes potencialmente sensíveis das medidas numéricas. Filtra campos numéricos constantes ou com mais de um valor distinto a cada duas linhas. Os agrupadores têm de dois a oito valores distintos. Usa pelo menos 40 pares não nulos nos contrastes de F.2. Não há garantia de amostra representativa ou anonimização. Uma associação estatística não determina uma regra de negócio.

O [gerador](../../healthbench/inference.py) e o perfilador desconhecem tabelas, códigos e convenções do SIHRD9. O adaptador limita acesso ao esquema e aos catálogos autorizados. A geração lê apenas a pergunta e as evidências do trabalho preparado, o esquema e as instruções do braço. Os IDs de pareamento, resultados anteriores, recorte das 98 perguntas, referências e avaliador ficam fora das mensagens. Perfis agregados, candidatos de catálogos autorizados, esquema e pergunta seguem ao provedor. As linhas de resultado, previsões, planos e esclarecimentos ficam locais.

### Generalidade

Os testes em [test_inference.py](../../tests/test_inference.py) usam tabelas sintéticas em SQLite e DuckDB, variações de nomes, exclusão de colunas, supressão de grupos pequenos, clientes simulados, proteção contra escrita e abstenção. Também montamos e serializamos os três contextos localmente em 20 bancos do Spider dev (1.034 perguntas, 80 tabelas) e 11 do BIRD Mini-Dev (500 perguntas, 75 tabelas), sem catálogos públicos adicionais. É uma verificação de compatibilidade. Não houve inferência nem medição de acurácia nesses bancos.

## Reprodução

Para verificar os dois controles e reconstruir os seis contrastes, inclusive McNemar e Holm, basta a biblioteca padrão do Python. O comando também confere o cálculo dos custos nos registros agregados de tokens.

```bash
python3 -m research.inference_tables
```

Para repetir o estudo é preciso ter autorização, os arquivos e o ambiente do [estudo brasileiro](../2026-12-20-sihrd9/README.md), o lote privado D.1 com séries em `base` e o lote privado E em `prev`. Use um novo diretório. A auditoria deve terminar sem erro. Ative a venv de D.1 na raiz antes de executar os comandos.

```bash
set -e
source_dir="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
: "${base:?defina o lote D.1}" "${prev:?defina o lote de descoberta E}"
mkdir -p runs
out=$(mktemp -d "$PWD/runs/f-luna-XXXXXXXX")
(cd "$source_dir" && DATABASE_PATH="$db" .venv/bin/python -m eval.run_eval --validar) > "$out/audit.log"
python -m pip install --no-deps --target "$out/deps" duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$out/deps${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.inference prepare --out "$out" --base "$base" --prev "$prev" --source "$source_dir" --db "$db"
cmp "$out/f3.json" "$prev/e1.json"
```

Somente o próximo comando faz chamadas pagas. Os trabalhos são intercalados por pergunta com semente fixa. Para retomar, repita o comando com a mesma pasta. Respostas já salvas e alinhadas são preservadas.

```bash
python -m research.inference generate --out "$out" --workers 20
```

A pontuação opera em leitura local. Para acompanhar a coleta durante a execução, acrescente `--follow` ao comando de pontuação. Os limites são 30 segundos, 100 mil linhas e 32 MB por resultado. O DuckDB usa oito threads, 20 GB de memória e até 8 GB temporários. Uma execução concluída pode ser reutilizada somente para SQL idêntico na mesma pergunta entre os braços novos. Falhas, recusas e gerações não são compartilhadas.

```bash
python -m research.inference score --out "$out" --base "$base" --source "$source_dir" --db "$db"
python -m research.inference_freeze --out "$out" --base "$base" --prev "$prev" --source "$source_dir"
```

O exportador valida hashes, IDs, pontuação dos controles, reaproveitamentos e uso antes de conferir as tabelas em `$out/aggregates`. Em `paired.csv`, a unidade é uma pergunta na ordem do manifesto. Os indicadores `alternative` e `clarification` registram preenchimento em F.2. `planned` indica presença de granularidade e colunas visíveis em F.3. Esses campos não avaliam a qualidade da explicação. Em `usage.csv`, os custos usam as [tarifas históricas](../2026-12-20-variability/README.md) e os tempos medem geração por requisição. A duração depende da concorrência e da carga da máquina. Nova geração pode resultar em SQL diferente.
