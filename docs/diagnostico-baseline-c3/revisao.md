# Revisão qualitativa de 48 divergências residuais

Inspeção assistida por IA da [amostra determinística](amostra.csv). Os números são ordinais de cada partição, a partir de 1. O sorteio por hash foi restrito à categoria residual `other`. Os 12 casos do Spider, 24 do BIRD e 12 do EHRSQL descrevem padrões para investigar. As diferenças abaixo são indícios, sem adjudicação independente ou prova de causalidade. Uma pergunta pode admitir mais de uma leitura e a referência também pode ter problemas.

## Spider

| Ordinais | Diferença entre previsão e referência |
|---|---|
| 162, 473, 446 | Contar grupos ou retornar a contagem de cada grupo, separar pessoas homônimas e separar torneios com mesmo nome. |
| 134, 806, 805, 421 | Conversão numérica, desempate adicional, níveis de pontuação em vez de três linhas e inclusão de todos os máximos. Em 806 até o critério secundário de ordem pode mudar os três escolhidos. |
| 760, 778, 636 | A unicidade foi medida antes ou depois de restringir a população. Um quantificador admitiu máximo ou mínimo. A exclusão por canal difere da exclusão por país. |
| 7, 706 | O nome do artista substituiu o da canção. A busca por parte do nome da forma de governo incluiu categorias adicionais. |

## BIRD Mini-Dev

| Ordinais | Diferença observada |
|---|---|
| 327, 326, 496, 72 | Item individual ou descrição completa, participantes distintos ou presenças, pares de elementos ou vínculos, nomes de cartas ou impressões. |
| 207, 22, 422 | Coluna de região ou distrito, classificação da escola ou modalidade, campo laboratorial diferente e filtro adicional sobre o exame. |
| 40, 93, 219, 246, 91 | Conversão de código, ordem numérica ou textual, população como número ou texto, arredondamento intermediário e formato do ano retornado. |
| 424, 333, 363, 84, 190 | Códigos de ausência e negação, cores e raças desconhecidas, tradução vazia, valores válidos no denominador. |
| 447, 153, 95, 46, 185 | Filtros adicionais de coorte, consumo positivo, idioma, tipo de escola e nome da liga podem mudar quais registros entram na agregação. |
| 182, 480 | Uma lista ordenada virou só o primeiro nível. Duas medidas lado a lado viraram grupos em linhas distintas. |

## EHRSQL

| Ordinais | Diferença observada |
|---|---|
| 269, 212 | A referência identifica o primeiro horário e pode recuperar eventos simultâneos. A previsão escolhe uma linha pelo identificador. Também há diferenças no vínculo à internação. |
| 234, 267 | O nome do exame e o valor da medição substituem respectivamente o tipo de espécime e o rótulo da saída. |
| 41 | Converter para data elimina a parte horária mantida pela referência. |
| 545 | Última leitura versus verificação de valores fora da faixa ao longo da internação. |
| 628, 629 | Pessoas vivas e idade recalculada versus internações ainda abertas e idade registrada na internação. |
| 21, 24 | Soma de custos versus valores distintos, sem o mesmo filtro de tipo do evento. |
| 109, 121 | Entrada versus saída, diferença entre dias de calendário versus duração e ausência da restrição à internação atual. |

## Verificações direcionadas fora da amostra

- Nos ordinais clínicos 441 e 442, a comparação sensível a caixa produzia um falso que coincidia com a referência. Ao recuperar a grafia armazenada, a previsão passou a encontrar registros nos 12 meses anteriores ao relógio. A referência consultava o ano civil anterior. A janela errada estava mascarada.
- Em BIRD, todas as 15 abstenções em `thrombosis_prediction` continham ao menos um número simultaneamente na pista e no SQL de referência, ausente da pergunta pelo critério de [recortes](README.md). As oito de `toxicology` envolviam codificação de rótulos ou ligações químicas. A disponibilidade da pista na fase de análise não implica que o modelo poderia inferi-la da pergunta.
- Foram conferidas as 11 consultas de BIRD com subconsultas correlacionadas positivas dos ordinais 56, 57, 59, 63, 111, 115, 172, 179, 205, 208 e 212. A variante com IN completou todas, com divergências em 63, 115 e 212. O timeout 231 ficou fora da transformação. Não há prova de equivalência geral entre as reescritas.
