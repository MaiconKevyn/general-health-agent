# RQ3 | O que uma auditoria de falhas posteriores deixaria de fora?

Esta análise pós-hoc usa o D.1 congelado com GPT-6 Luna. O [protocolo](protocol.md) descreve a seleção, os denominadores, os pesos e a semente. Em cada pergunta elegível, só comparamos o SQL de R1 e a referência nos bancos modificados. R2 e R3 classificam a estabilidade no banco original.

## Reprodução local

Na raiz, com Python 3.12+ e a biblioteca padrão, execute

```bash
python3 -m research.rq3_tables
```

O [verificador](../../research/rq3_tables.py) confere os hashes dos [insumos](inputs.sha256), reconstrói as [contagens](counts.csv) e os [intervalos](intervals.csv) e exige igualdade byte a byte. O modo `--write` foi usado só para criar arquivos inéditos. Não há chamadas ao modelo, acesso a bancos ou reexecução das consultas. Os [testes](../../tests/test_rq3_tables.py) também conferem pesos e valores publicados.

## Resultados

Dos 2.169 acertos iniciais, 22 dependeram de normalização. Restaram 2.147 pares elegíveis. Nas oito intervenções, cada par conta no máximo uma vez. O filtro estrito descarta a intervenção de capitalização e diferenças restritas a vazio versus nulo ou a escalares distantes em até 10⁻⁶.

| Esquema | Famílias elegíveis | Divergências entre três acertos | Divergências com falha posterior | Fração omitida ao revisar só falhas posteriores |
|---|---:|---:|---:|---:|
| MIMIC-IV | 125 | 39/638 | 6/62 | 39/45 (86,67%) |
| eICU | 146 | 30/614 | 8/95 | 30/38 (78,95%) |
| MIMIC-III | 144 | 33/647 | 10/91 | 33/43 (76,74%) |
| Total | 415 | 102/1.899 | 24/248 | 102/126 (80,95%) |

| Medida agrupada | Estimativa | Intervalo descritivo de 95% |
|---|---:|---:|
| Frequência entre três acertos | 5,37% | 3,63–7,31% |
| Frequência com falha posterior | 9,68% | 5,62–14,15% |
| Falha posterior menos três acertos | +4,31 p.p. | +0,45 a +8,49 p.p. |
| Fração das divergências omitida | 80,95% | 73,20–88,04% |

A Figura 1A condiciona nos três acertos e a 1B nas divergências estritas. As 10.000 réplicas preservam conjuntamente as duas categorias por família e o peso de cada esquema. Calculamos a diferença dentro de cada réplica. As proporções por esquema são descritivas. Os intervalos agregados não medem incerteza sobre a contagem observada, que é conhecida. Descrevem a variação obtida ao reamostrar famílias nas condições observadas.

## Decisão sobre a etapa C

Recomendamos encerrar este artigo com a etapa B. A maior frequência de divergência com falha posterior pode favorecer uma revisão dirigida quando o objetivo é encontrar mais casos por consulta. Os acertos repetidos concentram a maioria das divergências e precisam estar representados para descrever esse grupo. Nenhum desses fatos determina uma alocação ótima ou identifica qual consulta está clinicamente correta.

Como ilustração aritmética, revisar os 248 casos com falha posterior cobriria 24 divergências. Com o mesmo orçamento, uma amostra aleatória simples dos 2.147 pares teria expectativa de 248 × 126 / 2.147 = 14,55 divergências. Esse valor é uma expectativa calculada sobre a coorte conhecida. Não executamos um experimento de políticas. A comparação pressupõe acesso aos rótulos de acerto das rodadas e custo uniforme.

Para um estudo separado, definir antes da avaliação o objetivo (encontrar divergências ou estimar prevalência), os sinais disponíveis sem gabarito, os custos e orçamentos. Comparar amostragem aleatória, prioridade por instabilidade, alocação mista e diversidade de famílias com o mesmo orçamento em perguntas independentes. Medir rendimento e cobertura por grupo. Para estimar prevalência, registrar probabilidades de inclusão positivas e ponderar as observações. Só retomar essa etapa com esses critérios e uma amostra independente.
