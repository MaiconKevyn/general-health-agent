# Quando dois SQLs que acertaram deixam de concordar?

[Protocolo e reprodução](../experiments/2026-12-20-robustness/README.md) · [Pares por cenário](../experiments/2026-12-20-robustness/pairs.csv) · [Tabela IX do artigo](../paper/main.tex)

**703 de 2.147 perguntas (32,74%) apresentaram pelo menos um contraexemplo** em oito intervenções independentes nos dados. O número cai para **287 (13,37%)** ao retirar a mudança de capitalização. Esse resultado mede a dependência da concordância em relação ao conteúdo do banco. Tanto o SQL de referência quanto o SQL gerado podem ter sua resposta alterada.

## O que testamos

Mantivemos o SQL de referência e o SQL de D.1 congelados na forma efetivamente executada pelo avaliador principal. Usamos EHRSQL 2024 v1.1.2 em MIMIC-IV (validação) e EHRSQL v1.5.0 em eICU e MIMIC-III (testes). Reexecutamos os 2.169 acertos originais no banco correspondente e em 24 cópias SQLite independentes, oito por esquema. O relógio de referência permaneceu fixo. O custo incremental de geração foi US$ 0. A EX e os dados originais permaneceram inalterados.

Os 2.169 controles reproduziram o resultado do avaliador. Em 22 acertos de MIMIC-IV, o resultado bruto já diferia antes da intervenção e o avaliador aceitava a diferença após normalização. Esses 22 pares também foram executados, mas ficaram fora da análise principal. Para os demais, exigimos igualdade de todas as linhas originais, com multiplicidade, ignorando a ordem. Um contraexemplo requer divergência simultânea no avaliador e nas saídas completas e confirmação dos dois resultados em nova execução.

| Esquema | Acertos EX | Elegíveis | Alguma saída mudou | Com contraexemplo | Proporção | Sem maiúsculas | Inversões entre acertos booleanos |
|---|---:|---:|---:|---:|---:|---:|---:|
| MIMIC-IV | 722 | 700 | 625 | 249 | 35,57% | 103 | 19/107 |
| eICU | 709 | 709 | 592 | 256 | 36,11% | 93 | 40/113 |
| MIMIC-III | 738 | 738 | 546 | 198 | 26,83% | 91 | 23/130 |
| Total | 2.169 | 2.147 | 1.763 | 703 | 32,74% | 287 | 82/350 |

As 17.176 comparações elegíveis (2.147 × 8) terminaram sem falhas ou instabilidade. A concordância persistiu nos oito cenários para 1.444 perguntas. Em 384 delas, nenhuma intervenção alterou a resposta de qualquer lado. A concordância nessas cópias não garante equivalência em outras instâncias.

## Quais mudanças revelaram diferenças?

A coluna “Exclusivas” conta perguntas que só divergiram naquele cenário. Os totais por linha se sobrepõem. Em 195 perguntas, mais de um cenário revelou diferenças. Cada intervenção partiu do original. Os deslocamentos de data preservam os intervalos entre eventos e podem alterar a inclusão em uma janela definida pela pergunta.

| Intervenção | MIMIC-IV | eICU | MIMIC-III | Divergências / válidos | Exclusivas | Vazio × nulo | 0 × 1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Datas −1 dia | 8 | 15 | 6 | 29/2.147 | 3 | 21 | 0 |
| Datas −30 dias | 39 | 48 | 37 | 124/2.147 | 6 | 104 | 1 |
| Datas −365 dias | 67 | 76 | 60 | 203/2.147 | 60 | 174 | 5 |
| Rótulos em maiúsculas | 203 | 194 | 146 | 543/2.147 | 416 | 89 | 98 |
| Medições ausentes | 21 | 2 | 21 | 44/2.147 | 7 | 4 | 0 |
| Empates de horário | 14 | 23 | 13 | 50/2.147 | 16 | 2 | 6 |
| Duplicação de observações | 4 | 4 | 5 | 13/2.147 | 0 | 0 | 2 |
| Observação na UTI seguinte | 0 | 0 | 0 | 0/2.147 | 0 | 0 | 0 |

A coluna “0 × 1” e o painel incluem todos os pares de escalares 0 e 1, inclusive contagens. Foram 111 perguntas distintas nessa situação. A análise de inversões booleanas usa somente os 350 acertos classificados como booleanos na auditoria anterior.

### Capitalização e dependência da referência

Das 543 divergências sob conversão para maiúsculas ASCII, em **399 mudou apenas a saída da referência**, em 8 mudou apenas a de D.1 e em 136 mudaram as duas. Houve 416 perguntas que só divergiram nessa intervenção. Por exemplo, em `v455` a referência procura o título do procedimento por igualdade direta e a previsão usa `COLLATE NOCASE`. Mudar a caixa pode fazer a referência retornar 0 enquanto a previsão continua retornando 1.

Em 376 dos 543 pares divergentes havia uma operação potencialmente tolerante à caixa em D.1 e nenhuma na referência. Esse padrão aparece em 480 dos 2.147 pares originais. Essa análise sintática posterior detecta operações em qualquer parte do SQL. Não identifica causalmente qual expressão alterou o resultado. O teste altera os dados depois de gerar e validar o SQL. Não mede o efeito de repetir a recuperação de valores ou a validação local em um banco novo.

### Tempo, empates e dados ausentes

Os três deslocamentos de data expuseram diferenças em 216 perguntas distintas. Em 222 perguntas houve pelo menos uma divergência entre zero linhas e resultado apenas nulo em algum dos oito cenários. Nessa categoria, 211 pares tinham ordenação com limite no SQL de referência e mínimo ou máximo na previsão. Por exemplo, escolher a primeira linha de um conjunto vazio não produz linhas. O máximo da mesma coluna pode produzir uma linha com valor nulo.

Entre os 350 acertos booleanos originais, 104 apresentaram alguma diferença e 82 geraram respostas binárias opostas em pelo menos uma cópia. Sem a intervenção de capitalização, 23 dos 350 divergiram e 12 retornaram valores opostos. Uma inversão compara a referência e D.1 dentro do mesmo cenário. Não basta que as duas consultas mudem juntas em relação ao original.

As intervenções em observações têm alcance diferente. Apagamos medidas somente onde a coluna permitia nulo, o que exclui o resultado obrigatório dos exames no eICU. Para empates, aproximamos horários de um mesmo dia e grupo ao primeiro horário. Isso muda a hora e a ordenação relativa. Na duplicação e na cópia para a próxima UTI, preservamos a associação com paciente e internação. As 104 observações com vínculo inconsistente no MIMIC-III foram mantidas e excluídas como fonte de novos registros. As cópias entre episódios acrescentaram apenas 52, 319 e 1.066 observações em MIMIC-IV, eICU e MIMIC-III, respectivamente. A cópia entre episódios alterou a resposta de apenas seis perguntas. Isso limita o que podemos concluir das zero divergências. Quando ao menos uma saída mudou, os empates revelaram diferenças em 50 de 78 perguntas, a ausência de medidas em 44 de 126 e a duplicação em 13 de 17. Esses subconjuntos têm tamanhos e composições diferentes.

## Sensibilidade e relação com a análise anterior

| Recorte | Perguntas com contraexemplo | Proporção das 2.147 elegíveis |
|---|---:|---:|
| Oito cenários | 703 | 32,74% |
| Sem capitalização | 287 | 13,37% |
| Sem capitalização, descontando também vazio/nulo e proximidade numérica | 126 | 5,87% |

Os dois últimos recortes são análises posteriores à inspeção do MIMIC-IV. No último, ignoramos apenas divergências vazio/nulo ou escalares numéricas com diferença absoluta de até 0,000001. Uma pergunta permanece se tiver outra divergência. Das 287 perguntas restantes sem capitalização, 161 saíram da contagem exclusivamente por vazio/nulo. A tolerância numérica não retirou nenhuma. Entre as 216 com divergências temporais, 43 permaneceram com pelo menos uma diferença nos cenários de data após o mesmo desconto. A ausência e uma resposta negativa continuam sendo coisas distintas.

Recuperamos 11 dos 11 contraexemplos do [estudo anterior](revisao-semantica.md). Ao aplicar os mesmos dois deslocamentos de 30 e 365 dias ao conjunto ampliado, encontramos 211 perguntas com divergência. Os seis cenários adicionais acrescentaram 492 perguntas distintas à união. A extensão compartilha os dados anteriores e não é uma replicação independente.

## Conclusão para o CBMS

O estudo mostra que a concordância em uma instância pode esconder diferenças de comportamento e que a estimativa depende das intervenções e da forma de comparar os resultados. O desenho não separa automaticamente uma falha de interpretação de D.1 de uma suposição do próprio gabarito. Não se deve descontar essas divergências da EX nem apresentar a taxa como risco para pacientes. Os resultados são descritivos e condicionados aos acertos, com perguntas de famílias repetidas em versões adaptadas de bases públicas.

Para a próxima avaliação técnica, priorizamos três verificações. Primeiro, explicitar se o contrato de saída distingue zero linhas, uma linha nula e uma resposta negativa. Depois, testar como selecionar uma medição quando há vários registros no mesmo horário. Por fim, comparar no futuro a revalidação de literais após mudar a grafia dos dados com a execução do SQL congelado. Essas hipóteses ainda não representam ganhos medidos.

A [revisão clínica independente](../experiments/2026-12-20-clinical-review/README.md) fica como trabalho futuro. Não houve pareceres humanos. Uma avaliação posterior poderá distinguir quais diferenças alteram a interpretação clínica e quais dependem de como a aplicação exibe dados ausentes.
