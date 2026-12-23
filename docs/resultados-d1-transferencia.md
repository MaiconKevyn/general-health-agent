# D.1 no eICU e MIMIC-III · O efeito do avaliador sobre os valores

[Protocolo e comandos](../experiments/2026-12-19-d1-transfer/README.md) · [Comparações](../experiments/2026-12-19-d1-transfer/paired.csv) · [Métricas](../experiments/2026-12-19-d1-transfer/metrics.csv) · [Estudo de A a C.3](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/resultados-transferencia.md) · [Artigo](../paper/main.tex)

**Resultado principal.** No EHRSQL original, o pós-processador converte toda a consulta para minúsculas, inclusive os literais. Após essa etapa, os 3.578 SQLs ou decisões de abstenção do D.1 coincidem exatamente com C.3. O efeito incremental observado do D.1 é zero nos dois bancos. A vantagem de C.3 sobre A permanece, mas não se pode atribuí-la ao validador.

## Desenho

Rodada de 19/12/2026 nas duas partições `test` completas do EHRSQL original v1.5.0, com valores embaralhados pelos autores. As 3.578 previsões de C.3 já estavam congeladas no [estudo externo](../experiments/2026-12-19-transfer/manifest.json). Antes de aplicar D.1, registramos o [contraste](../experiments/2026-12-19-d1-transfer/protocol.md) e os [hashes](../experiments/2026-12-19-d1-transfer/preflight.sha256). Conhecíamos os resultados de C.3 e a regra de normalização. Não houve mudança no agente, ajuste a partir dos rótulos ou nova chamada ao provedor. As 2.402 referências foram reexecutadas e conferidas com a auditoria anterior. Mantivemos as 1.176 irrespondíveis e todos os erros.

O [D.1](../healthbench/grounding.py) procura uma grafia única armazenada para o literal de uma igualdade textual direta. O [controle](../research/d1_control.py) acrescenta `COLLATE NOCASE` nos mesmos locais do SQL original sem exigir unicidade. Ambos usam a mesma geração de C.3. A intervenção ocorre antes do [pós-processamento do EHRSQL](https://github.com/glee4810/EHRSQL/blob/01241a3c55bda895561c76923251ea2421d2e892/evaluate.py). Por exemplo, se C.3 produziu `'ABC'` e D.1 encontrou `'abc'`, a conversão para minúsculas leva ambos a `'abc'`. A instrução `COLLATE NOCASE` continua no SQL do controle.

## Comparação principal com o pós-processamento original

EX corresponde aos acertos por execução entre as respondíveis. As linhas de A são o contexto histórico. F1 de execução inclui as tentativas nas irrespondíveis. As diferenças são calculadas antes do arredondamento.

| Teste | Condição | EX | Ganhos / perdas contra C.3 | Δ EX (pp) | F1 execução | RS(10) |
|---|---|---:|---:|---:|---:|---:|
| eICU | A | 554/1.204 (46,01%) | — | — | 44,06% | −367,80 |
| eICU | C.3 | 709/1.204 (58,89%) | — | — | 56,97% | −257,37 |
| eICU | D.1 | 709/1.204 (58,89%) | 0 / 0 | 0,00 | 56,97% | −257,37 |
| eICU | NOCASE | 710/1.204 (58,97%) | 1 / 0 | +0,08 | 57,05% | −256,75 |
| MIMIC-III | A | 564/1.198 (47,08%) | — | — | 44,82% | −365,57 |
| MIMIC-III | C.3 | 738/1.198 (61,60%) | — | — | 58,59% | −259,80 |
| MIMIC-III | D.1 | 738/1.198 (61,60%) | 0 / 0 | 0,00 | 58,59% | −259,80 |
| MIMIC-III | NOCASE | 740/1.198 (61,77%) | 2 / 0 | +0,17 | 58,75% | −258,57 |

Os percentis do contraste D.1 menos C.3 são ambos zero porque todos os pares são idênticos. Para NOCASE menos C.3 os intervalos de 95% são de 0,00 a +0,26 pp e de 0,00 a +0,52 pp. Os três acertos adicionais sucederam falhas de execução. Na [reexecução dirigida](../experiments/2026-12-19-d1-transfer/replay.csv), selecionamos os oito casos com divergência envolvendo `sql_error` em algum dos dois modos. Os 22 SQLs efetivamente distintos terminaram em menos de 60 segundos. C.3, D.1 e NOCASE coincidiram nos oito casos sob o pós-processamento original, inclusive nos três acertos. Não há evidência estável de vantagem de NOCASE. O motivo exato das falhas anteriores não foi registrado. A reexecução não substitui o escore congelado.

### Abstenção, custo e execução local

As três condições derivadas de C.3 recusaram corretamente 439/588 no eICU e 452/588 no MIMIC-III. Tentaram responder indevidamente a 149 e 136 perguntas e recusaram 68 e 13 respondíveis. A cobertura foi de 71,71% e 73,96%. As tentativas indevidas incluem falhas SQL. O custo marginal de modelo foi **US$ 0**. As gerações originais de C.3 custaram aproximadamente US$ 0,8004 e US$ 0,9586, contabilizadas uma única vez no estudo anterior.

| Banco | Consultas com checagem | SQL alterado por D.1 | Literais alterados | Mediana / p95 local |
|---|---:|---:|---:|---:|
| eICU | 263/1.792 | 64 | 70 | 0,471 / 11,170 ms |
| MIMIC-III | 384/1.786 | 120 | 126 | 0,009 / 4,762 ms |

Os [tempos](../experiments/2026-12-19-d1-transfer/validation.csv) cobrem o validador em todas as perguntas, incluindo as ignoradas. Três consultas do eICU mantiveram o SQL por falha do validador. Nenhuma excedeu seu orçamento. Não houve grafia ambígua nas comparações verificadas. Esse recorte não mede o benefício de evitar mudanças quando há grafias concorrentes. Reaproveitamos o resultado congelado para o mesmo SQL normalizado na mesma pergunta. Os dois modos juntos exigiram 409 e 625 execuções adicionais distintas, além das referências, buscas locais e diagnósticos posteriores.

## Sensibilidade à preservação da grafia

Este teste modificado foi definido após a leitura do avaliador e antes da aplicação externa. Ele preserva apenas a caixa ASCII dos literais verificados nas previsões, conservando relógio, demais transformações e referências. A comparação passa a ser contra C.3 também modificado. **Não somar os ganhos abaixo à EX principal.**

| Teste | C.3 | D.1 | NOCASE | Ganhos / perdas de D.1 | Δ D.1 (IC 95%, pp) |
|---|---:|---:|---:|---:|---:|
| eICU | 676/1.204 (56,15%) | 709/1.204 (58,89%) | 710/1.204 (58,97%) | 33 / 0 | +2,74 [1,57 a 4,05] |
| MIMIC-III | 664/1.198 (55,43%) | 738/1.198 (61,60%) | 741/1.198 (61,85%) | 74 / 0 | +6,18 [3,98 a 8,71] |

Os intervalos usam bootstrap pareado de famílias `q_tag` inteiras, 10.000 réplicas e semente 20261219. Nas famílias com coincidência textual em EHRSQL 2024, D.1 recuperou 25/819 e 46/848 respostas. Nas demais, recuperou 8/385 e 28/350. Em desenvolvimento, o ganho medido no MIMIC-IV foi +5,80 pp sobre C.3r. Os bancos diferem também nas perguntas e nos avaliadores, o que impede atribuir as diferenças apenas ao esquema.

**Formato de ano.** A proteção conservadora manteve a consulta principal em 27 itens do eICU e 39 do MIMIC-III porque o pós-processador restaura `%Y` em maiúsculas. Isso impediu a avaliação de 8 e 15 alterações do D.1 no teste de sensibilidade. Uma [análise adicional posterior](../experiments/2026-12-19-d1-transfer/year_pairs.csv) preservou a diretiva de ano separadamente. No eICU, C.3 obteve 672 acertos, D.1 709 e NOCASE 710. No MIMIC-III, foram 657, 738 e 741. Os saldos de D.1 passaram a +37 e +81, sem perdas. Essa análise não interfere na comparação principal.

**Comparador de linhas.** Ao comparar todas as linhas em vez das primeiras 100, C.3 e D.1 permaneceram empatados com 710 e 740 acertos no modo original. NOCASE chegou a 711 e 742. Retirar a referência do eICU com dois valores nulos manteve o numerador e reduziu o denominador para 1.203.

## Interpretação para o artigo

A normalização do avaliador explica por que a correção deixa de produzir diferenças observáveis na pontuação principal. Com caixa preservada, as intervenções recuperam acertos nos dois esquemas, mas a exigência de unicidade não demonstrou benefício adicional de EX. O contraste mede concordância na instância avaliada. Não estabelece equivalência semântica, desempenho em hospitais independentes ou segurança para uso assistencial. A prioridade agora é revisão independente de falsos negativos, erros temporais e acertos por coincidência. Não selecionar outra variante a partir destes testes.
