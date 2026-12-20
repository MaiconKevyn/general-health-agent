# Diagnóstico dos erros do Baseline C.3

[Estudo de origem](../../experiments/2026-12-19-c3/README.md) · [Comparação das versões](../resultado-baseline-c3.md) · [Grupos](grupos.csv) · [Testes](intervencoes.csv) · [Recortes](recortes.csv) · [Revisão de 48 casos](revisao.md)

**A primeira oportunidade é validar a grafia dos valores na própria coluna.** Esse teste recuperou acertos nos três conjuntos e teve o maior saldo clínico. Em seguida, investigar como definir a população e o tempo de referência. No BIRD, distinguir falta de regra externa, representação de valores ausentes e consulta lenta. No Spider, definir se grupos sem eventos devem aparecer.

Análise retrospectiva sobre a execução congelada do C.3. O custo estimado da geração original foi US$ 1,0764. Nenhuma nova chamada ao modelo. Os testes reexecutam SQL em SQLite local. Não alteram o agente, o gabarito congelado ou as métricas oficiais. Não se devem somar ganhos entre testes, pois há sobreposição. Foram conferidos hashes, alinhamento e auditoria dos sete lotes.

## 1. Onde estão os erros

| Conjunto | EX nas respondíveis | Resultado divergente | Falha ao executar | Recusa indevida | Tentativa indevida | Erros / total | Falhas em todas as versões |
|---|---:|---:|---:|---:|---:|---:|---:|
| Spider 1.0 dev | 799/1.034 (77,27%) | 230 | 0 | 5 | 0 | 235/1.034 | 174 |
| BIRD Mini-Dev SQLite | 219/500 (43,80%) | 236 | 19 | 26 | 0 | 281/500 | 193 |
| EHRSQL 2024 valid | 657/931 (70,57%) | 260 | 2 | 12 | 30 | 304/1.163 | 183 |
| Total | 1.675/2.465 (67,95%) | 726 | 21 | 43 | 30 | 820/2.697 | 550 |

**726/820 (88,54%)** são consultas executadas com resultado divergente. Corrigir apenas sintaxe ou timeout deixa a maioria dos erros intacta. A EX mede concordância em uma instância e os comparadores diferem por conjunto. Um resultado diferente pode vir de uma ambiguidade, de uma convenção ou de um problema na referência. Um resultado igual também pode esconder uma consulta incorreta.

Dos 820 erros, 550 (67,07%) ocorreram nas sete variantes. Os outros 270 já tiveram acerto em pelo menos uma condição. Isso descreve sobreposição. Selecionar retrospectivamente a variante certa para cada pergunta exigiria um oráculo.

| Referência que acertou onde C.3 errou | Spider | BIRD | EHRSQL respondíveis | EHRSQL irrespondíveis |
|---|---:|---:|---:|---:|
| B.1 | 15 | 38 | 46 | 4 |
| C.1 | 16 | 34 | 50 | 8 |
| C.2 | 11 | 28 | 38 | 5 |

As linhas podem compartilhar perguntas. Os ganhos na direção inversa estão na [comparação pareada](../../experiments/2026-12-19-c3/paired.csv). Os casos em [erros.csv](erros.csv) usam ordinal a partir de 1, base, resultado, grupo principal, acerto de cada controle e indicador de recuperação por grafia. `never=1` significa erro nas sete versões. As colunas de controles de [grupos.csv](grupos.csv) contam regressões de C.3.

## 2. EHRSQL — valores, tempo e abstenção

### Grafia e cobertura do perfil

A [sondagem de grafia](../../research/spelling_probe.py) usa SQLGlot para localizar igualdades diretas entre coluna e literal textual. Resolve tabelas e aliases locais, exige uma única fonte quando a coluna não está qualificada e ignora SQL com collation explícita. Consulta a coluna em modo somente leitura com `NOCASE` do SQLite, limitado a caixa ASCII. Só substitui o literal se houver uma grafia diferente e única sob comparação binária entre as correspondências. Não usa a referência para escolher a forma escrita. Não mede o custo de implantar essa consulta na aplicação.

| Conjunto | Consultas alteradas | Erros recuperados | Acertos perdidos | Saldo em EX |
|---|---:|---:|---:|---:|
| EHRSQL | 94 | 63 | 2 | +6,55 pp |
| BIRD | 10 | 7 | 0 | +1,40 pp |
| Spider | 3 | 3 | 0 | +0,29 pp |

Esse teste elevaria a concordância clínica de 657 para **718/931 (77,12%)** nos arquivos salvos. É um resultado de simulação. A regra foi escolhida após inspecionar os mesmos erros.

Em teste separado, aplicar `NOCASE` somente a igualdades em `long_title` recuperou 58 resultados em 89 consultas modificadas, sem perdas. O [perfil atual](../../healthbench/linking/profiler.py) admite até 4.096 valores e 96 caracteres. As colunas de título dos dicionários clínicos de procedimentos e diagnósticos têm respectivamente 85.254 e 106.308 títulos distintos, com máximos de 163 e 228 caracteres. As duas estão fora do perfil. Uma consulta local dirigida pode evitar enviar o dicionário inteiro ao modelo. A autorização de acesso, os limites de leitura e a proteção de dados também precisam valer para essa busca.

As duas perdas no teste genérico expuseram consultas com janela temporal incorreta que acertavam por coincidência. Ver [revisão](revisao.md). Isso limita a interpretação da EX como acurácia semântica.

### O que sobra dos rankings

- Nas 167 referências com ranking denso, há 75 falhas, incluindo 72 divergências, duas falhas de coluna e uma recusa indevida. Em 50 dessas 75, a pergunta também delimita um período relativo a outro evento. A grafia resolve 22 das 50. Ainda restam 28 nesse cruzamento.
- Independentemente de ranking, entre 126 perguntas com janela entre eventos pelo modelo de pergunta anotado, o C.3 acertou 52. Das 74 falhas, 27 foram sensíveis à grafia. Examinar em seguida o evento inicial, intervalo permitido, vínculo por pessoa ou internação e repetição do evento. O recorte mede exposição, sem demonstrar que todos os erros são temporais.
- Em 49 perguntas sobre custos, houve 20 acertos. Aparecem confusões entre custo por evento e despesa total e no código do tipo de evento. Nos recortes de mortalidade, percentil e idade dos pacientes atualmente internados, o C.3 teve 0/7 em cada. São famílias pequenas. Em uma delas, considere a diferença entre uma pessoa viva e uma internação em aberto.
- Selecionar o único agregado de soma, média, mínimo ou máximo, usando a primeira coluna como alternativa, recuperou 20 resultados e não perdeu acertos nas 917 consultas clínicas executadas. Retornar a primeira coluna de forma fixa perdeu 261 acertos no Spider e 100 no BIRD. Reforçar a decisão da projeção pela pergunta evita transformar a convenção clínica em regra global.

### Confiabilidade

C.3 recusou 202/232 irrespondíveis e tentou responder a 30. Das 30, B.2 havia recusado 12 corretamente. A troca integral por B.2 custaria acurácia nas respondíveis. A cobertura de C.3 foi 81,60%, RS(0) de 73,86 e RS(10) de −177,21.

Uma triagem retrospectiva por expressões em inglês sobre gráficos de setores, agrupamento por algoritmo, dose recomendada e restrições de gênero alcançou 17 perguntas clínicas, das quais 12 eram tentativas indevidas e cinco já eram recusas corretas. No BIRD sinalizou uma pergunta já recusada, no Spider nenhuma. Uma recusa compulsória nesses casos recuperaria 12 decisões clínicas, sem perdas observadas. A seleção foi feita depois de ler os erros. Validar capacidade, suporte da evidência e risco em uma amostra externa antes de adotar políticas de recusa. Corrigir recusas nas irrespondíveis não aumenta a EX das respondíveis.

## 3. BIRD — informação ausente e execução

- **Códigos e convenções de ausência.** Tratar nomes com marcador textual e medidas iguais a zero como ausentes em `superhero` recuperou 24/50 perguntas, sem perdas. Todos os 24 casos falharam nas sete variantes. É um teste específico dessa base. Zero pode ser legítimo em outra coluna. A oportunidade é perfilar distribuições e recuperar documentação autorizada para interpretar os códigos.
- **Evidência externa.** O protocolo omite `evidence`. Das 26 recusas indevidas, 15 pertencem a `thrombosis_prediction` e oito a `toxicology`. As mesmas 15 do primeiro banco dependem de números segundo um indício lexical. Em 21 perguntas há número na pista e na referência, ausente do texto da pergunta. Houve três acertos, 15 recusas, duas divergências e uma falha de execução. O teste ignora 0, 1 e 100 e compara numerais como texto. A presença de um numeral não prova que o conhecimento esteja indisponível no banco. Uma condição futura com pistas deve ser publicada separadamente.
- **Falhas SQL.** Foram 12 timeouts, três erros de coluna, dois de sintaxe e dois de JSON. Em 11 timeouts com `EXISTS` correlacionado positivo, a reescrita local com `IN` terminou em todos e encontrou oito resultados corretos. Ganho retrospectivo de 1,60 pp. Como só testamos falhas, não medimos regressões se a regra for aplicada globalmente. Avaliar planos e custo antes de reescrever.
- **Resultados divergentes.** Há 38 casos residuais com resposta vazia ou um único nulo diante de referência não vazia. Interpretar símbolos de elementos sem distinção de caixa recuperou oito entre 11 modificadas. Esse teste se sobrepõe à sondagem geral. Na [amostra residual](revisao.md) aparecem também unidade de contagem, população, filtros e interpretação de campos.

## 4. Spider — cardinalidade e sensibilidade à referência

| Sondagem | Casos alterados | Ganhos | Perdas | Leitura |
|---|---:|---:|---:|---|
| Trocar junção esquerda por interna | 70 | 25 | 1 | +2,32 pp. Verificar se entidades sem evento devem aparecer. |
| Retirar conversões numéricas simples | 44 | 13 | 0 | +1,26 pp. Comparar afinidade do campo e ordenação textual antes de escolher. |
| Limitar extremos a uma linha | 231 | 7 | 19 | −12 acertos. Preservar distinção entre empates e cardinalidade fixa. |
| Retirar DISTINCT de contagens | 92 | 6 | 36 | −30 acertos. A escolha depende da entidade contada. |
| Remover espaços na referência em um banco de voos | 80 | 20 | 19 | Sensibilidade da referência, sem crédito ao agente. |
| Ignorar caixa em literais da referência | 301 | 7 | 0 | Também altera o gabarito, sem crédito ao agente. |

Há 24 divergências residuais em que uma referência limitada a uma linha já aparece entre várias linhas da previsão, além de 16 diferenças de largura. Isso não demonstra que todos sejam empates genuínos. A revisão identifica ainda mudanças no nível de agrupamento e no escopo de negações.

## 5. Prioridade experimental

1. **Validar valores textuais sob demanda** com grafia única, acesso restrito e registro de colisões, custo e latência. Preservar o mesmo modelo e prompt para isolar a intervenção. O saldo exploratório foi de 71 acertos nos três conjuntos.
2. **Separar interpretação temporal e definição de população** da grafia, mantendo os quatro controles de projeção e ranking. Avaliar datas de início e fim, contexto da internação, evento versus entidade e grupos sem ocorrências.
3. **Avaliar regras de negócio documentadas** em condição separada no BIRD. Isolar os efeitos do acesso à evidência e do perfil de sentinelas. Não inferir limites clínicos ausentes por tentativa.
4. **Medir abstenção e execução em trilhas separadas.** Para abstenção, acompanhar tentativas indevidas, recusas indevidas e RS. Para execução, medir timeouts e divergências com o mesmo limite de tempo.

Todas as oportunidades são exploratórias. Reservar novos exemplos e idealmente outro esquema clínico antes de defender generalização. O número de acertos recuperados em bases já vistas não estima o ganho esperado em produção.

## 6. Método e reprodução

Cada erro recebe um único grupo descritivo por prioridade em [c3_inventory.py](../../research/c3_inventory.py). Primeiro vêm abstenção, tentativa indevida e falha SQL. Nas divergências, primeiro se registra a sensibilidade aos testes da lista `PRIORITY` de cada conjunto. Depois vêm projeção por oráculo, presença da única linha de referência, largura diferente com resultados não vazios, vazio ou nulo, ranking denso residual e outros. A projeção por oráculo verifica se existe algum subconjunto de colunas que iguale a referência, com os limites de [diagnose_b1.py](../../research/diagnose_b1.py). Não é uma regra disponível durante a geração. A categoria `precision` mede proximidade numérica na tolerância de 10⁻⁹. As categorias são sinais operacionais, não laudos causais. Em `other` ficaram 93 casos no Spider, 160 no BIRD e 90 no EHRSQL. Foram examinados 48 deles, selecionados ordenando o SHA-256 de `c3|conjunto|ordinal` em cada partição.

Em [intervencoes.csv](intervencoes.csv), `n` é o número de casos avaliados por cada sondagem, `errors` indica falhas da transformação e `untested` é o complemento na partição completa. Os testes por expressão regular de [probes.py](../../research/probes.py) são aproximados. `fold_metric` combina a mudança de caixa em igualdades, a projeção de medida e a conversão de booleanos. `fold_metric_unique` também retira duplicatas. Os recortes de [recortes.csv](recortes.csv) podem se sobrepor. `topic_*` usa a primeira correspondência da função `topic` nos modelos de pergunta anotados. `dense_event_window` é a interseção das referências com DENSE_RANK e as anotações com janela relativa. O total de erros de cada recorte é `n − correct`. As decisões do avaliador oficial permanecem intactas.

Para conferir a origem sem rede, use Python 3.12+ na raiz. O comando de tabelas não exige dados privados. Os arquivos listados em SHA256SUMS são relativos à raiz.

```bash
python3 -m research.tables --study experiments/2026-12-19-c3
shasum -a 256 -c docs/diagnostico-baseline-c3/SHA256SUMS
```

Para repetir o diagnóstico local, restaure os [dados e lotes privados](../../experiments/2026-12-19-c3/README.md) das sete variantes e use o ambiente registrado no estudo, com SQLGlot 30.41.0. A análise só executa consultas locais. O inventário verifica os lotes, combina as observações por ordinal e reexecuta os testes sobre timeouts. As decisões orientadas pelo gabarito ficam restritas a `research/`. Os arquivos individuais ficam em `runs/`.

```bash
(
  set -eu
  out=runs/diagnosis-c3-repeat-01
  doc=docs/diagnostico-baseline-c3
  mkdir -m 700 "$out"
  shasum -a 256 -c "$doc/preflight.sha256"
  shasum -a 256 -c "$doc/sondagem.sha256"
  shasum -a 256 -c "$doc/inputs.sha256"
  .venv/bin/python -m research.diagnose_c3 --out "$out/probes"
  .venv/bin/python -m research.spelling_probe --out "$out/spelling.csv"
  .venv/bin/python -m research.c3_inventory "$out"
  for f in erros grupos intervencoes recortes amostra
  do
    cmp "$out/$f.csv" "$doc/$f.csv"
  done
  .venv/bin/python -m pytest -q tests/test_c3_diagnosis.py tests/test_manuscript.py
)
```

O [protocolo inicial](protocolo.md) e a [sondagem adicional](sondagem.md) distinguem o desenho original da hipótese surgida após a inspeção. A anotação de famílias de perguntas é uma entrada local suplementar identificada em `inputs.sha256`. Os [resultados originais](../../experiments/2026-12-19-c3/metrics.csv) e seu manifesto foram preservados. A [cópia histórica do manuscrito](../../paper/history/2026-12-19-c3.tex) corresponde ao hash de `paper/main.tex` registrado antes do diagnóstico.
