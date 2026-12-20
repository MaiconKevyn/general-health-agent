# Diagnóstico de B.1 antes do Baseline C

[Estudo congelado](../../experiments/2026-12-19-b1/README.md) · [Grupos de erros](grupos.csv) · [Intervenções e regressões](intervencoes.csv) · [Revisão qualitativa](revisao.md) · [Artigo](../../paper/main.tex)

**A oportunidade clínica mais forte é acertar qual medida devolver e como tratar empates.** As duas mudanças juntas recuperaram 120 resultados no EHRSQL em uma simulação retrospectiva. Regras de saída fixas prejudicaram os demais conjuntos. A segunda oportunidade é identificar como cada banco representa os valores, inclusive em dicionários grandes. Para o Spider, a decisão sobre incluir grupos sem eventos merece um teste separado.

Análise exploratória de 19/12/2026. Usei as previsões já salvas, a mesma versão dos bancos e os comparadores locais. Nenhuma nova chamada ao modelo, custo adicional de API de US$ 0. A geração histórica de B.1 custou cerca de US$ 0,9416. Nenhuma alteração ao agente, aos gabaritos congelados ou aos escores. Os testes medem sensibilidade no próprio conjunto que motivou as hipóteses. Os grupos podem compartilhar perguntas entre testes. Uma coincidência de resultados em uma instância não comprova equivalência semântica.

## 1. Onde B.1 errou

| Partição | EX nas respondíveis | Resultado divergente | Geração ou execução falhou | Recusa indevida | Tentativa em irrespondível | Falhas totais |
|---|---:|---:|---:|---:|---:|---:|
| Spider 1.0 dev | 801/1.034 (77,47%) | 228 | 0 | 5 | — | 233 |
| BIRD Mini-Dev SQLite, sem evidência | 225/500 (45,00%) | 228 | 23 | 24 | — | 275 |
| EHRSQL 2024 valid | 566/931 (60,79%) | 353 | 1 | 11 | 31 | 396 |
| Total | 1.592/2.465 (64,58%) | 809 | 24 | 40 | 31 | 904 |

Nas 232 irrespondíveis, B.1 recusou corretamente 201 (86,64%). A EX clínica exclui as 232. O total de falhas em 2.697 decisões inclui as 31 tentativas indevidas. Das 904 falhas, 809 (89,49%) executaram e divergiram. Um reparador que só recebe exceções SQL tem alcance restrito.

| Conjunto | B errado → B.1 certo | B certo → B.1 errado | Ambos erraram | A, B, B.1 e B.2 erraram | B.2 acertou entre as falhas de B.1 |
|---|---:|---:|---:|---:|---:|
| Spider | 13 | 16 | 217 | 178 | 15 |
| BIRD | 35 | 46 | 229 | 202 | 33 |
| EHRSQL | 94 | 38 | 358 | 310 | 57 |
| Total | 142 | 100 | 804 | 690 | 105 |

A tabela inclui abstenções. No EHRSQL, os 94 ganhos correspondem a 89 respostas e 5 recusas corretas. As 38 perdas dividem-se em 34 e 4. B.2 recuperou 42 respostas e 15 recusas que B.1 errou, mas perdeu 54 respostas e 4 recusas que B.1 acertou. Escolher a variante com acesso ao gabarito inflaria os resultados. O [pareamento](../../experiments/2026-12-19-b1/paired.csv) permite conferir as comparações.

## 2. EHRSQL 2024

Em 138 das 353 divergências o SQL retornou múltiplas colunas. Em 90 a referência tinha linhas e a previsão veio vazia ou com um único nulo. São sinais de forma e de filtro. Um agregado zero também pode ocultar um filtro incorreto.

| Teste sobre as previsões salvas | Recuperou | Perdeu | Saldo | EX hipotética sobre 931 |
|---|---:|---:|---:|---:|
| Apenas primeira coluna | 51 | 0 | +51 | 617/931 (66,27%) |
| Seleção de medida | 76 | 0 | +76 | 642/931 (68,96%) |
| Apenas empates em ranking | 12 | 0 | +12 | 578/931 (62,08%) |
| Medida e empates | 120 | 0 | +120 | 686/931 (73,68%) |
| Apenas igualdade textual sem distinguir caixa | 43 | 3 | +40 | 606/931 (65,09%) |
| Medida, empates e caixa só em títulos | 175 | 0 | +175 | 741/931 (79,59%) |
| Medida, empates e caixa em todas as igualdades elegíveis | 179 | 3 | +176 | 742/931 (79,70%) |

**Projeção.** Se uma única expressão projetada contém SUM, AVG, MIN ou MAX, o teste retém essa expressão. Nos demais casos usa a primeira coluna. As 76 recuperações vieram de respostas com várias colunas. A normalização adicional de booleanos não mudou decisões nesse teste. Entre as 35 perguntas sobre medidas por período, B.1 acertou 3. Projetar a medida recuperou 25 das 32 restantes. Em geral uma data pode ser indispensável para interpretar a série. Eliminar o período só porque o avaliador espera uma medida isolada seria uma decisão inadequada para um produto clínico.

**Ranking.** Nas 164 consultas elegíveis com COUNT, ordenação descendente e limite entre 2 e 10, o teste conserva todos os resultados dos primeiros k valores distintos da chave principal com DENSE_RANK. Há 16 acertos originais e 148 divergências nesse recorte. Juntar projeção e empates recupera 79 dessas divergências, das quais 35 também mudam com a projeção isolada. Fora do recorte, a projeção recupera outras 41. Assim, 76 + 12 + 32 casos que exigiram ambos os ajustes = 120. Já entre as 167 referências com DENSE_RANK, B.1 acertou 16, recusou 2 e errou o resultado em 149. O teste mais amplo recupera 101 e deixa 48 divergências. As duas populações são definidas por SQLs diferentes.

**Vocabulário.** A igualdade sem distinção de caixa só em `long_title` recuperou 39 casos em 91 consultas alteradas, sem regressões. Em 33 dos 39 o agente não tinha vinculado nenhuma coluna a valores. Os dicionários de diagnóstico e procedimento têm 106.308 e 85.254 títulos distintos. O [perfilador atual](../../healthbench/linking/) descarta vocabulários acima de 4.096 ou com entradas acima de 96 caracteres. Vale testar uma busca local limitada e sob demanda, com proteção das colunas sensíveis. Expandir a comparação para todas as igualdades elegíveis recuperou quatro casos adicionais e perdeu três. Em um deles, o acerto original ocultava uma divergência entre ano civil e janela móvel.

**Interação.** Dos 179 casos recuperados no teste mais amplo, 76 já mudam com a medida, 43 com caixa e 12 com empates. Outros 6 mudam com medida e caixa, 32 com medida e empates e 10 restantes só aparecem na combinação completa entre os testes realizados. Não testamos todas as combinações possíveis. O resultado de 79,70% é um cenário retrospectivo especializado, sem evidência de transferência.

**Confiabilidade.** A [revisão das 31 tentativas indevidas](revisao.md) identificou seis pedidos de recomendação ou restrição e quatro envolvendo eventos esperados. SQL sobre o histórico pode produzir uma resposta plausível para outra pergunta. Medir também as 11 recusas indevidas, a cobertura e RS(10) impede que um aumento indiscriminado das recusas pareça progresso.

## 3. BIRD Mini-Dev

**É o conjunto com a menor EX e as falhas mais variadas.** Em `thrombosis_prediction` foram 60 falhas em 86 casos, das quais 45 resultados divergentes e 15 recusas. Em `toxicology`, 24/32, incluindo sete recusas. Juntos concentram 22 das 24 recusas. Todas as 24 tinham evidência externa disponível no dataset. O protocolo omite essa evidência. Entre os pedidos aparecem definições de normalidade, traduções entre siglas e nomes e códigos de classificação. Uma condição com evidência deve ser identificada separadamente. O agente não deve inventar limites clínicos.

| Hipótese retrospectiva | Cobertura | Recuperou | Perdeu | Saldo sobre 500 |
|---|---:|---:|---:|---:|
| Interpretar certos marcadores como ausentes em `superhero` | 50 | 25 | 0 | +5,00 pp |
| Comparar símbolos de elementos sem distinguir caixa em `toxicology` | 12 | 9 | 0 | +1,80 pp |
| Reescrever subconsultas correlacionadas após timeout | 17 | 12 | — | +2,40 pp |

Esses recortes são disjuntos. Somados retrospectivamente, corresponderiam a 271/500 (54,20%). As duas primeiras regras foram escolhidas após inspeção do banco. Em `superhero` o teste substitui por nulo o hífen em nome completo e o zero em peso e altura. Em outro campo, zero pode ser uma observação válida e o hífen pode indicar uma classe. O candidato generalizável é obter o significado de marcadores pela documentação e pelo perfil de cada coluna, com verificação da hipótese.

Dos 23 erros de geração ou execução, 17 estouraram o limite de 30 segundos. Nos 17 casos revisados, reescrevi 16 subconsultas positivas com EXISTS como testes de pertinência e uma contagem correlacionada como agrupamento. Todos terminaram e cinco continuaram divergindo. O teste só alcança timeouts e não estima o risco de reescrever consultas que já funcionavam. Os seis demais casos envolvem dois JSONs malformados, duas colunas inexistentes, uma falha de sintaxe e um uso inválido de agregação.

Entre as 228 divergências, só duas passaram ao selecionar ou reordenar colunas com auxílio da referência. Outras duas passaram com tolerância numérica de 10⁻⁹. A [amostra de 20 divergências residuais](revisao.md#bird-mini-dev) incluiu sete casos de representação e seis de população e filtros. Não há sinal de que uma regra única de projeção deva liderar a intervenção neste conjunto.

## 4. Spider 1.0

- **População das junções.** Em 70 consultas com LEFT JOIN, substituí-lo por JOIN recuperou 25 e perdeu uma. O saldo seria +24/1.034 (+2,32 pp), chegando a 825/1.034. No ordinal 23, incluir estádios sem concertos produz linhas com contagem zero que a referência omite. A pergunta nem sempre explicita a inclusão dos zeros. Dos 25 ganhos, 23 eram erros das quatro versões.
- **Empates.** Em 26 divergências a única linha da referência com LIMIT 1 já estava entre várias devolvidas. Isso é compatível com empates ou filtros amplos. Acrescentar LIMIT 1 indiscriminadamente às 219 consultas elegíveis com extremos ou ranking sem limite recuperou 7 e perdeu 13. A mesma política de empates não serve para todas as perguntas.
- **Tipos e gabaritos.** Remover conversões numéricas recuperou 13 sem perdas, nove em `car_1`. No ordinal 126, os 406 valores de potência estão armazenados como texto. A comparação da referência aceita, por exemplo, o texto “95” como maior que 150. Reproduzir essa comparação prejudicaria a interpretação numérica. Marcar para revisão.
- **Espaços e caixa.** Somente como auditoria, aparar espaços em três campos na execução da referência de `flight_2` transformou 19 divergências em concordâncias e 20 concordâncias em divergências. Ignorar caixa na referência alterou sete erros para acertos. Alterar apenas a previsão recuperou três. Esses testes de referência não entram em nenhuma proposta de ganho.
- **Duplicação.** Remover DISTINCT de COUNT recuperou 6 e perdeu 35. Retirar DISTINCT do SELECT recuperou 2 e perdeu 30. É necessário identificar a unidade contada e a multiplicidade da junção.

## 5. Ordem sugerida para os próximos experimentos

1. **Separar medida, dimensões de saída e empates.** Partir de B.1 e comparar duas mudanças isoladas e sua combinação, mantendo uma geração. Distinguir “qual valor?”, “valor por período” e “quais entidades empatadas?”. Avaliar ganhos e perdas nas três bases. A primeira coluna sozinha recupera 51 no EHRSQL, mas perde 259 no Spider e 112 no BIRD, com apenas um ganho em cada um destes dois últimos. Proibir regras de geração condicionadas ao dataset.
2. **Testar recuperação sob demanda em vocabulários grandes e interpretação de tipos.** Priorizar títulos e códigos validados por metadados locais, com limite de candidatos e uma ablação dos marcadores de ausência. Uma condição com documentação externa deve ficar separada da condição sem evidência do BIRD.
3. **Isolar população, direção e multiplicidade das relações.** Testar inclusão de grupos com zero ocorrências, unidade contada e vínculo com o episódio correto. Avaliar desempenho de consultas caras separadamente da correção do resultado.
4. **Tratar suporte da resposta como eixo independente.** Medir tentativas em irrespondíveis e recusas em respondíveis, junto com EX, RS(0), RS(10), custo e latência. Manter B.2 como comparador de abstenção.

Os três conjuntos já orientaram o desenvolvimento. Congelar a próxima especificação antes de gerar previsões, repetir o pareamento e reservar outro conjunto clínico para confirmação. Não usar IDs, anotações, padrões extraídos das referências nem o resultado do avaliador para decidir a resposta.

## 6. Reprodução e limites

A [classificação](../../research/error_inventory.py) atribui um grupo principal a cada falha para fechar as contagens. Primeiro entram as falhas de geração, tempo e decisão de responder. Para resultados divergentes, a prioridade varia por conjunto.

- Spider segue sensibilidade da referência a espaços e caixa, junções, conversões e caixa da previsão.
- BIRD segue marcadores, símbolos e tolerância numérica.
- EHRSQL segue medida, caixa, empates, medida com caixa e combinação completa.
- Nos casos restantes, procura-se uma projeção que coincida com a referência, uma linha correta entre várias, ranking denso na referência, resultado vazio ou nulo e largura divergente, nessa ordem. A busca de projeção exige conjuntos iguais de valores brutos por coluna e testa até 500 combinações sem repetição, com até seis colunas esperadas e doze devolvidas. É um diagnóstico com gabarito e pode perder equivalências aceitas após arredondamento.

O rótulo `other` cobre 101 casos do Spider, 151 do BIRD e 84 do EHRSQL, 336 no total. Não há causa isolada nesses casos. Os grupos de forma e referência também são sinais descritivos. A [amostra revisada](revisao.md) descreve as diferenças sem extrapolar sua prevalência. Em [grupos.csv](grupos.csv), `regression_vs_b` indica acerto em B e `never_correct` indica falha nas quatro condições.

Em [intervencoes.csv](intervencoes.csv), cada linha compara o teste à mesma previsão de B.1. `n` é o número de casos avaliados pela intervenção, inclusive controles que podem não mudar. `errors` conta falhas da intervenção, tratadas como não acertos. Os demais casos permanecem como em B.1. `rank_metric` restringe a projeção ao recorte elegível de ranking. `rank_metric_all` mantém a projeção também fora dele. O teste de caixa usa COLLATE NOCASE do SQLite para igualdades com literais, limitado ao alfabeto ASCII. O [código dos testes](../../research/probes.py) inclui regras específicas apenas para diagnóstico. Os testes por expressão regular não constituem um reescritor SQL geral. As consultas de ranking têm controle de reserialização.

Usar o [ambiente do estudo](../../experiments/2026-12-19-b1/README.md) com os dados e as quatro pastas originais de previsões. Executei em Python 3.14.6, SQLite 3.50.4 e SQLGlot 30.41.0. SQLGlot é opcional e usado apenas na análise. A auditoria verifica os hashes e reavalia os resultados executados antes de testar as alterações. O processo preserva os limites de consulta, usa quatro trabalhadores e interrompe em caso de divergência na pontuação original. Tempo e carga local podem afetar a reprodução.

```bash
shasum -a 256 -c docs/diagnostico-baseline-b1/SHA256SUMS
.venv/bin/python -m pip install sqlglot==30.41.0
out="runs/diagnosis-b1-$(date +%Y%m%d-%H%M%S)"
.venv/bin/python -m research.diagnose_b1 --out "$out" &&
.venv/bin/python -m research.error_inventory "$out" &&
diff -u docs/diagnostico-baseline-b1/grupos.csv "$out/grupos.csv" &&
diff -u docs/diagnostico-baseline-b1/intervencoes.csv "$out/intervencoes.csv"
python3 -m research.tables --study experiments/2026-12-19-b1
.venv/bin/python -m pytest -q
```

Os CSVs por conjunto, `erros.csv` e `amostra.csv` permanecem em `runs/`. O ordinal começa em 1 dentro de cada conjunto. Os recortes de período e ranking seguem os [subconjuntos clínicos](../../research/cohorts.py). A revisão qualitativa é interpretativa. Verifique licenças e privacidade antes de distribuir derivados.
