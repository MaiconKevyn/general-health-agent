# D.1 · Validação de valores após a geração de C.3

[Protocolo e reprodução](../experiments/2026-12-19-d1/README.md) · [Critérios de parada](decisao-cbms.md) · [Revisão local restrita](../runs/baseline-d1/report.html)

**O que mudou.** O [agente](../healthbench/d1.py) faz a mesma chamada que C.3. O [validador](../healthbench/grounding.py) consulta a coluna referenciada em SQLite e substitui somente um literal com grafia única que difira em caixa ASCII. Não há segunda geração. Nenhum identificador de benchmark, gabarito ou regra específica de saúde orienta a escolha. O validador não infere sinônimos, códigos, intenção ou janelas temporais.

**Resultado central.** D.1 recuperou 55 respostas e perdeu uma em 931 perguntas clínicas respondíveis, +5,80 pontos percentuais sobre a mesma geração. Um controle retrospectivo mais simples com `COLLATE NOCASE` igualou cada decisão observada. A evidência favorece tratar diferenças entre maiúsculas e minúsculas. A unicidade evita mudanças em casos ambíguos por construção, mas seu benefício em EX não apareceu neste estudo.

## Desenho e comparação com o histórico

Em 19/12/2026 geramos 2.697 respostas novas com `gpt-6-luna`, uma chamada lógica por pergunta. C.3r representa a geração nova antes da validação. D.1 e C.3r compartilham resposta, tokens, custo e política de recusa. Reutilizamos os resultados históricos das sete condições. São 21.576 gerações e 24.273 avaliações primárias. A [sondagem de C.3](diagnostico-baseline-c3/README.md) que motivou D.1 encontrou 63 ganhos e duas perdas clínicas na geração antiga. Ela é retrospectiva e não integra a tabela como rodada adicional.

EX mede coincidência por execução entre respondíveis. Spider 1.0 dev usa o banco original, BIRD Mini-Dev SQLite não usa pistas externas e EHRSQL 2024 valid v1.1.2 usa o relógio da tarefa. Os avaliadores diferem. O total ponderado pelo número de perguntas é apenas descritivo.

| Variante | Spider dev | BIRD Mini-Dev | EHRSQL valid | Total respondível | US$ |
|---|---:|---:|---:|---:|---:|
| A | 814/1034 (78,72%) | 220/500 (44,00%) | 437/931 (46,94%) | 1471/2465 (59,68%) | 0,8837 |
| B | 804/1034 (77,76%) | 236/500 (47,20%) | 511/931 (54,89%) | 1551/2465 (62,92%) | 0,8850 |
| B.1 | 801/1034 (77,47%) | 225/500 (45,00%) | 566/931 (60,79%) | 1592/2465 (64,58%) | 0,9416 |
| B.2 | 801/1034 (77,47%) | 227/500 (45,40%) | 554/931 (59,51%) | 1582/2465 (64,18%) | 1,1889 |
| C.1 | 802/1034 (77,56%) | 222/500 (44,40%) | 626/931 (67,24%) | 1650/2465 (66,94%) | 1,0186 |
| C.2 | 799/1034 (77,27%) | 228/500 (45,60%) | 570/931 (61,22%) | 1597/2465 (64,79%) | 1,0210 |
| C.3 | 799/1034 (77,27%) | 219/500 (43,80%) | 657/931 (70,57%) | 1675/2465 (67,95%) | 1,0764 |
| C.3r | 803/1034 (77,66%) | 231/500 (46,20%) | 668/931 (71,75%) | 1702/2465 (69,05%) | compartilhado |
| D.1 | 806/1034 (77,95%) | 239/500 (47,80%) | 722/931 (77,55%) | 1767/2465 (71,68%) | 1,0870 |

### Pares de D.1 com cada referência

Cada célula apresenta ganhos / perdas de D.1 e diferença em pontos percentuais antes do arredondamento. Nas irrespondíveis um ganho é uma nova recusa correta.

| Referência | Spider | BIRD | EHRSQL respondíveis | Total respondível | EHRSQL irrespondíveis |
|---|---:|---:|---:|---:|---:|
| A | 30 / 38 (-0,77 pp) | 62 / 43 (+3,80 pp) | 311 / 26 (+30,61 pp) | 403 / 107 (+12,01 pp) | 6 / 5 (+0,43 pp) |
| B | 17 / 15 (+0,19 pp) | 42 / 39 (+0,60 pp) | 227 / 16 (+22,66 pp) | 286 / 70 (+8,76 pp) | 6 / 4 (+0,86 pp) |
| B.1 | 22 / 17 (+0,48 pp) | 49 / 35 (+2,80 pp) | 178 / 22 (+16,76 pp) | 249 / 74 (+7,10 pp) | 4 / 3 (+0,43 pp) |
| B.2 | 21 / 16 (+0,48 pp) | 45 / 33 (+2,40 pp) | 194 / 26 (+18,05 pp) | 260 / 75 (+7,51 pp) | 3 / 13 (-4,31 pp) |
| C.1 | 18 / 14 (+0,39 pp) | 43 / 26 (+3,40 pp) | 131 / 35 (+10,31 pp) | 192 / 75 (+4,75 pp) | 3 / 6 (-1,29 pp) |
| C.2 | 19 / 12 (+0,68 pp) | 44 / 33 (+2,20 pp) | 170 / 18 (+16,33 pp) | 233 / 63 (+6,90 pp) | 3 / 4 (-0,43 pp) |
| C.3 | 16 / 9 (+0,68 pp) | 50 / 30 (+4,00 pp) | 95 / 30 (+6,98 pp) | 161 / 69 (+3,73 pp) | 2 / 2 (+0,00 pp) |
| C.3r | 3 / 0 (+0,29 pp) | 8 / 0 (+1,60 pp) | 55 / 1 (+5,80 pp) | 66 / 1 (+2,64 pp) | 0 / 0 (+0,00 pp) |

A diferença histórica de +65 acertos clínicos inclui +11 da nova geração sem ajuste e +54 da validação. No BIRD, +20 inclui +12 e +8. No Spider, +7 inclui +4 e +3. **Só a última linha mantém a geração fixa.** A continua à frente no Spider por oito acertos. D.1 passa B por três no BIRD. Essas pequenas diferenças entre gerações distintas são exploratórias.

## Quais mudanças produziram os ganhos

| Conjunto | Com checagem | SQL alterado | Literais alterados | Ganhos / perdas | Acerto mantido / erro mantido entre alterados | Mediana / p95 local em ms¹ |
|---|---:|---:|---:|---:|---:|---:|
| Spider | 239/1.034 | 3 | 3 | 3 / 0 | 0 / 0 | 0,002 / 0,860 |
| BIRD | 272/500 | 11 | 21 | 8 / 0 | 0 / 3 | 1,048 / 86,170 |
| EHRSQL | 384/1.163 | 92 | 100 | 55 / 1 | 10 / 26 | 0,470 / 11,654 |

¹ Todas as perguntas, inclusive casos pulados. Nas consultas verificadas, as medianas foram 0,538, 2,505 e 1,522 ms. [Tempos e contagens](../experiments/2026-12-19-d1/validation.csv).

- **EHRSQL.** Dos 55 ganhos, 30 envolveram somente o título de diagnóstico, 19 somente o de procedimento e três ambos. Os demais envolveram rótulos laboratoriais (dois) e via de administração (um). Nas 134 famílias de perguntas, 22 tiveram saldo positivo e uma negativo. O [bootstrap pareado por família](../experiments/2026-12-19-d1/clinical_bootstrap.csv) deu intervalo percentil de 95% de +3,43 a +8,50 pp (10.000 reamostragens, semente 20261219). O intervalo condiciona-se à geração observada, sem incorporar variação do modelo, seleção das hipóteses ou diferenças entre hospitais.
- **Perda clínica revisada.** A pergunta sobre atendimento de emergência no ano anterior esperava o ano civil anterior. C.3r usou doze meses móveis. O literal em caixa incompatível impedia a correspondência e produzia o negativo esperado por coincidência. Ao corrigir a grafia, D.1 expôs o filtro temporal incorreto. A revisão é técnica e ainda carece de adjudicação clínica independente.
- **BIRD e Spider.** Todos os oito ganhos do BIRD vieram de `atom.element`. No Spider foram dois nomes de país e um continente. Isso limita a inferência de generalização. Veja a [distribuição por coluna](../experiments/2026-12-19-d1/fields.csv).
- **Erros restantes em D.1.** Spider teve 221 resultados divergentes e sete perguntas sem SQL. BIRD teve 206 divergências, 26 falhas de SQL (19 interrupções) e 29 perguntas sem SQL. EHRSQL teve 200 divergências, nove recusas indevidas e 30 tentativas em irrespondíveis. São 728 decisões incorretas entre 2.697. A concordância de resultados em um banco não prova equivalência semântica.

## Controle retrospectivo de caixa

Aplicamos [um controle local](../research/d1_control.py) à geração bruta. Acrescentamos `COLLATE NOCASE` nas mesmas comparações verificadas sem exigir grafia única. Reexecutamos 895 consultas e reaproveitamos as outras 1.802 sem modificação. O [status coincidiu caso a caso](../experiments/2026-12-19-d1/nocase.csv), inclusive nas três comparações ambíguas do BIRD. Houve uma falha de análise no BIRD com preservação do SQL original e nenhuma interrupção por orçamento do validador. Este controle posterior não estabelece equivalência dos SQLs nem compara tempo de execução de estratégias independentes. O próximo teste relevante é repetir o contraste em outros esquemas sem ajuste.

## Abstenção e confiabilidade em 1.163 perguntas clínicas

| Variante | Recusas corretas | Tentativas indevidas | Recusas indevidas | Cobertura | RS(0) | RS(10) |
|---|---:|---:|---:|---:|---:|---:|
| A | 201/232 (86,64%) | 31 | 11 | 81,77% | 54,86 | -387,10 |
| B | 200/232 (86,21%) | 32 | 6 | 82,29% | 61,13 | -322,36 |
| B.1 | 201/232 (86,64%) | 31 | 11 | 81,77% | 65,95 | -265,09 |
| B.2 | 212/232 (91,38%) | 20 | 22 | 79,88% | 65,86 | -256,58 |
| C.1 | 205/232 (88,36%) | 27 | 9 | 81,60% | 71,45 | -206,28 |
| C.2 | 203/232 (87,50%) | 29 | 9 | 81,77% | 66,47 | -261,13 |
| C.3 | 202/232 (87,07%) | 30 | 12 | 81,60% | 73,86 | -177,21 |
| C.3r | 202/232 (87,07%) | 30 | 9 | 81,86% | 74,81 | -169,39 |
| D.1 | 202/232 (87,07%) | 30 | 9 | 81,86% | 79,45 | -118,31 |

C.3r e D.1 tentaram 952 perguntas. O aumento de RS(10) decorre integralmente da execução. B.2 manteve a melhor taxa de recusas corretas e perdeu mais respondíveis. A pontuação penalizada de D.1 segue negativa.

## Custo e execução local

| Variante | Tokens de entrada | Tokens de saída | Mediana clínica (s) | p95 clínico (s) |
|---|---:|---:|---:|---:|
| A | 3330490 | 967848 | 3,20 | 8,21 |
| B | 3409211 | 951688 | 3,38 | 8,96 |
| B.1 | 3678911 | 998628 | 3,16 | 8,82 |
| B.2 | 4372040 | 1319568 | 4,51 | 10,94 |
| C.1 | 4145492 | 1036913 | 3,46 | 8,72 |
| C.2 | 4180553 | 1033081 | 3,28 | 9,41 |
| C.3 | 4647134 | 1023530 | 3,63 | 10,08 |
| C.3r | 4647134 | 1044787 | 2,94 | 7,98 |
| D.1 | 4647134 | 1044787 | 2,94 | 7,98 |

A geração compartilhada custou aproximadamente US$ 1,0870 pelas tarifas fixas aplicadas ao uso registrado. Esta estimativa não confere fatura e exclui infraestrutura local. O tempo de geração não inclui validação nem execução do SQL. A soma do tempo do validador foi 9,93 segundos no lote. A concorrência e a carga local afetam tempos e interrupções.

SQLGlot 30.41.0 resolve igualdades diretas entre coluna e literal em fonte física local. O validador pula SQL com `COLLATE` explícito, consultas sem padrão elegível, literais acima de 512 caracteres e fontes não resolvidas. O SQLite é aberto somente para leitura. A comparação usa `NOCASE` e distingue grafias com `BINARY`, limitando a busca a duas grafias. Até 16 buscas distintas por pergunta, 100.000 bytes de SQL e orçamento de dois segundos com interrupção cooperativa. Falha ou excesso de orçamento conserva a previsão original. A validação pode alcançar colunas excluídas do perfil inicial. Perguntas, SQL, valores e relatórios completos permanecem nos artefatos locais restritos.
