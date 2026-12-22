# H.16 | Planejamento por granularidade e cardinalidade

[Protocolo anterior à coleta](protocol.md) · [Comparação agregada](overall.csv) · [Métricas por conjunto](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Antes e depois da revisão](drafts.csv) · [Estratégias](strategies.csv) · [Ativação](routes.csv) · [Decisões](decisions.csv) · [Intervenções](issues.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

**A H.16 acertou 340 de 514 respondíveis (66,15%), contra 353 da H.14 (68,68%).** Ganhou 23 perguntas e perdeu 36. Nas 86 irrespondíveis, recusou corretamente 74 contra 68. A H.14 continua sendo a opção de menor custo e maior EX entre as duas nesta amostra. A H.16 merece investigação quanto às recusas.

## Intervenção

A [H.16](../../healthbench/h16.py) parte da [H.14](../2026-12-21-h14/README.md). A H.15 entra apenas como controle histórico. Preservamos candidatos de valores, entradas do catálogo, relógio, dialeto, instruções de projeção e ranking, revisão seletiva de campos e validação de grafia. Fizemos 600 novas gerações. A H.16 muda em conjunto as evidências disponíveis na geração, a instrução e o formato de resposta.

1. O [perfil de cardinalidade](../../healthbench/linking/cardinality.py) inspeciona cada banco autorizado antes das perguntas. Preserva a composição das chaves primárias e observa chaves estrangeiras simples. Para nomes iguais entre tabelas, exige um indício de chave em pelo menos um lado. Para classificar a multiplicidade de uma ligação, verifica a repetição em cada lado entre pelo menos dez valores distintos compartilhados. Uma chave estrangeira com suporte insuficiente pode aparecer como desconhecida. O perfil não guarda os valores amostrados.
2. A recuperação seleciona até seis chaves primárias, doze padrões de campos e oito vínculos por pergunta. O Luna declara a unidade de observação, a identidade, a granularidade da saída, os pares de chaves, a multiplicidade esperada, a estratégia e as etapas de agrupamento antes do SQL na mesma resposta estruturada. Em caso de abstenção, plano e SQL são nulos. A saída estruturada verifica a forma do plano. Não há garantia de que o SQL realize cada decisão declarada.
3. A revisão da H.14 recebe o novo rascunho e usa o grafo anterior. A revisão só permite substituir um campo em um predicado com evidência e proteção estrutural. Reaplicamos a validação de grafia, pontuamos todas as respostas com os mesmos avaliadores e comparamos cada rascunho com a saída final. Quando o SQL permaneceu idêntico, reutilizamos a pontuação desse item para a análise da revisão.

Os 34 perfis foram calculados sobre até 2.048 linhas por tabela, com limites descritos no [protocolo](protocol.md). Repetições podem ficar fora do prefixo. A sobreposição de nomes e valores não demonstra uma relação de negócio. A primeira inspeção local não retornou vínculos no SIHRD9 ao exigir um nome típico de identificador. Antes das chamadas ampliamos o critério de forma uniforme para aceitar também evidência de distinção observada. Essa adaptação e a reutilização de amostras de desenvolvimento limitam as conclusões sobre transferência.

## Resultados pareados com GPT-6 Luna

Cada conjunto tem 100 perguntas. EX inclui as recusas indevidas e falhas no denominador das respondíveis. O SIHRD9 usa DuckDB e os cinco demais conjuntos usam SQLite. Os ganhos e perdas da H.16 são relativos à H.14.

| Conjunto | D.1 | H.10 | H.14 e H.15 | H.16 | EX H.16 | Ganhos / perdas | Recusas corretas H.14 → H.16 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 51 | 64 | 71 | 72/100 | 72,00% | 4 / 3 | — |
| Spider | 79 | 80 | 80 | 78/100 | 78,00% | 1 / 3 | — |
| BIRD Mini-Dev | 55 | 54 | 54 | 52/100 | 52,00% | 8 / 10 | — |
| EHRSQL 2024 · MIMIC-IV | 63 | 64 | 64 | 57/80 | 71,25% | 1 / 8 | 16 → 17 de 20 |
| EHRSQL · eICU | 40 | 42 | 42 | 42/67 | 62,69% | 5 / 5 | 26 → 28 de 33 |
| EHRSQL · MIMIC-III | 39 | 42 | 42 | 39/67 | 58,21% | 4 / 7 | 26 → 29 de 33 |
| **Total** | **327** | **346** | **353** | **340/514** | **66,15%** | **23 / 36** | **68 → 74 de 86** |

Na H.16, houve 491 execuções nas respondíveis, 11 recusas indevidas e 12 falhas. A H.14 teve 494 execuções, 14 recusas indevidas e seis falhas. Nas irrespondíveis, a H.16 recuperou sete recusas e perdeu uma, com 12 tentativas de resposta. O CM-DAVINT médio nas respondíveis subiu de 36,85% para 38,41%, enquanto EX caiu 2,53 pontos percentuais. Similaridade de componentes e concordância do resultado avaliam propriedades diferentes. Nenhuma comprova equivalência semântica.

Os três esquemas EHRSQL passaram de 148 para 138 acertos em 214 respondíveis, com dez ganhos e 20 perdas. No MIMIC-IV houve queda de 8,75 pontos percentuais. O teste bilateral exato de McNemar deu p = 0,0391 antes do ajuste e p = 0,2344 após Holm. Nos outros cinco testes primários, p ajustado = 1. Nenhum alcançou 5% após a correção. A rodada única não separa os efeitos do contexto, do formato e da variabilidade da geração.

No SIHRD9, a H.16 teve 70 resultados exatos e dois aceitos com colunas extras. A H.14 tinha os mesmos 70 exatos e um com colunas extras. Ambas acertaram quatro das 11 falhas iniciais da série F. A H.2 continua à frente no SIHRD9 isolado com 87 acertos, mas teve 297/514 no conjunto das seis amostras.

## Decomposição e erros

- O rascunho da H.16 acertou 333/514. Frente à H.10, que gerou os rascunhos da H.14, houve 22 ganhos e 35 perdas. A revisão seletiva da H.14 foi acionada 125 vezes sobre os novos rascunhos e alterou nove predicados temporais documentados no SIHRD9, com sete ganhos e nenhuma perda frente ao próprio rascunho. A revisão anterior também havia acrescentado sete acertos à H.10. A diferença líquida entre as variantes já aparece na primeira etapa.
- Das 36 perdas frente à H.14, 32 consultas executaram e retornaram resultados divergentes, duas foram recusadas e duas falharam na execução. Em inspeção exploratória do SELECT externo com SQLGlot, cinco passaram a listar mais expressões, incluindo três das oito perdas no MIMIC-IV. Em 29 a quantidade permaneceu igual e em duas a H.16 se absteve. A comparação de largura é descritiva e não determina a causa de uma divergência.
- Dos 515 planos, 349 declararam junções, 93 apontaram uma relação de um para muitos ou muitos para muitos e 88 declararam múltiplas etapas de agrupamento. A estratégia de pré-agregação teve três ganhos e seis perdas frente à H.14. O filtro por existência teve cinco ganhos e seis perdas. As estratégias foram escolhidas pelo modelo em perguntas distintas e não constituem grupos aleatórios.
- A tabela agregada inclui os 20 controles e variantes presentes nos seis conjuntos, contando a H.16 e o rascunho histórico H.2r. O CM agregado fica vazio quando faltam medições por pergunta. Frente à D.1, foram 46 ganhos e 33 perdas. Frente à H.11, foram 35 ganhos e 32 perdas e o mesmo total de recusas corretas, com quatro ganhos e quatro perdas nas irrespondíveis. A H.15 havia preservado todas as consultas da H.14. Os 157 contrastes por conjunto incluem também controles disponíveis apenas em algumas bases.

## Custo e decisão

As 600 gerações custaram US$ 0,4169 e as 125 revisões US$ 0,0458, totalizando US$ 0,4627 pelas tarifas históricas e tokens registrados. A H.14 somou US$ 0,3760 nas mesmas etapas. O aumento estimado foi de 23,0%. A soma das latências da API por pergunta teve mediana de 5,84 s e percentil 95 de 15,79 s. As estimativas excluem preparação de catálogo e trabalho local.

Mantemos a H.14 como referência de EX. Para uma ablação futura, vale separar o efeito do perfil de cardinalidade do efeito de exigir o plano estruturado e testar um seletor em perguntas inéditas. Os dados atuais não demonstram benefício de habilitar o planejamento em todas as perguntas.

## Conferência e reprodução

O verificador `python3 -S -m research.h16_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6, H.10 e H.14. Somente `generate` usa a API paga neste fluxo, com novas gerações e revisões seletivas. São enviados a pergunta, o esquema, o SQL inicial dos casos ativos, o dialeto, os valores candidatos e o relógio quando disponíveis, além das alternativas e entradas recuperadas com seus tipos de evidência e o perfil relacional selecionado. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h16-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --h14 "$PWD/runs/h14-luna-20261221" --out "$out")
python -m research.h16 prepare "${args[@]}"
python -m research.h16 generate "${args[@]}"
python -m research.h16 score "${args[@]}"
python -m research.h16_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.
