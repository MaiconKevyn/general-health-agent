# Efeito de cada intervenção na amostra

[Protocolo e fila de trabalho](README.md) · [Pares e recusas](matrix.csv) · [Interações](interactions.csv)

Cada número é a diferença de EX em pontos percentuais, intervenção menos controle. Valores positivos indicam melhora. **Pendente** indica um par ausente. O traço indica que a comparação está fora do recorte da linha. Zero pode esconder ganhos e perdas de mesma magnitude.

Uma passagem por condição, 100 perguntas por conjunto. A e B no SIHRD9 completam os pares históricos. N indica as respondíveis. A coluna de controle mostra a condição de referência. Para D.1, usamos a geração C.3 que de fato originou a previsão. “Com doc.” identifica os conjuntos onde existe documentação, mesmo quando o braço a omite. Nos três EHR, H.14 já opera sem documentação. As linhas que trocam uma cadeia inteira medem um efeito conjunto.

## Contrastes da v2

| RQ | Intervenção | Controle | SIHRD9 (N=100) | MIMIC-IV (N=80) | eICU (N=67) | MIMIC-III (N=67) | Spider (N=100) | BIRD (N=100) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| RQ1 | b | a | +2,00 | +8,75 | -2,99 | +2,99 | +1,00 | +2,00 |
| RQ1 | c3 | b | -4,00 | +18,75 | +11,94 | +20,90 | +1,00 | -4,00 |
| RQ1 | d1 | c3 | 0,00 | +6,25 | 0,00 | 0,00 | 0,00 | +2,00 |
| RQ2 | h4 | d1 | +3,00 | 0,00 | 0,00 | +2,99 | +1,00 | -1,00 |
| RQ2 | f4 | f3 | -1,00 | **Pendente** | **Pendente** | **Pendente** | **Pendente** | **Pendente** |
| RQ3 · com doc. | h8 | h7 | -18,00 | — | — | — | 0,00 | -1,00 |
| RQ3 · com doc. | h10 | h10_nodoc | +10,00 | — | — | — | 0,00 | +5,00 |
| RQ3 · com doc. | h14 | h14_nodoc | +17,00 | — | — | — | 0,00 | +5,00 |
| RQ3 | h14 | h14_noind | -2,00 | +6,25 | -4,48 | +2,99 | +1,00 | +5,00 |
| RQ3 · com doc. | h14_nodoc | h14_noind | -19,00 | — | — | — | +1,00 | 0,00 |
| RQ4 | g1 | d1 | **Pendente** | **Pendente** | **Pendente** | **Pendente** | **Pendente** | **Pendente** |
| RQ4 | h14 | h10 | +7,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| RQ4 | h14 | h13 | +2,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| RQ4 · com doc. | h14_nodoc | h10_nodoc | 0,00 | — | — | — | 0,00 | 0,00 |
| RQ5 · com doc. | h14_nodoc | d1 | +3,00 | — | — | — | +1,00 | -6,00 |
| RQ5 · EHR | h14 | d1 | — | +1,25 | +2,99 | +4,48 | — | — |
| RQ5 · com doc. | h14 | d1 | +20,00 | — | — | — | +1,00 | -1,00 |

## Comparações exploratórias

| RQ | Intervenção | Controle | SIHRD9 (N=100) | MIMIC-IV (N=80) | eICU (N=67) | MIMIC-III (N=67) | Spider (N=100) | BIRD (N=100) |
|---|---|---|---:|---:|---:|---:|---:|---:|
| RQ1 | b1 | b | — | +3,75 | +5,97 | +4,48 | +2,00 | -3,00 |
| RQ1 | c1 | b1 | — | +1,25 | +5,97 | +7,46 | -1,00 | -2,00 |
| RQ1 | c2 | b1 | — | +5,00 | +7,46 | +4,48 | 0,00 | +3,00 |
| RQ1 | c3 | b1 | — | +15,00 | +5,97 | +16,42 | -1,00 | -1,00 |
| RQ2 | b2 | b1 | — | +2,50 | -4,48 | -5,97 | -2,00 | +1,00 |
| RQ2 | e2 | d1 | +3,00 | — | — | — | — | — |
| RQ2 | e3 | d1 | 0,00 | — | — | — | — | — |
| RQ2 | e4 | d1 | +5,00 | — | — | — | — | — |
| RQ2 | e5 | d1 | +1,00 | — | — | — | — | — |
| RQ2 | f1 | e1 | -1,00 | — | — | — | — | — |
| RQ2 | f2 | e1 | -3,00 | — | — | — | — | — |
| RQ2 | f3 | e1 | +5,00 | — | — | — | — | — |
| RQ2 | f5 | f3 | +3,00 | — | — | — | — | — |
| RQ3 | f6 | f3 | +20,00 | — | — | — | — | — |
| RQ2 | h1 | f6 | +2,00 | — | — | — | — | — |
| RQ2 | h1 | f3 | — | -5,00 | +1,49 | +2,99 | -3,00 | -4,00 |
| RQ2 | h2 | h1 | +5,00 | -2,50 | -1,49 | 0,00 | -1,00 | +6,00 |
| RQ4 | h3 | draft | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | +1,00 |
| RQ4 | h11 | h10 | +5,00 | -2,50 | -7,46 | -7,46 | -1,00 | -1,00 |
| RQ4 | h12 | h10 | +6,00 | 0,00 | 0,00 | 0,00 | 0,00 | -1,00 |
| RQ4 | h13 | h12 | -1,00 | 0,00 | 0,00 | 0,00 | 0,00 | +1,00 |
| RQ4 | h15 | h14 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| RQ2 | h17 | h14 | +1,00 | -1,25 | 0,00 | -8,96 | -1,00 | -5,00 |
| RQ2 | h16 | h17 | 0,00 | -7,50 | 0,00 | +4,48 | -1,00 | +3,00 |
| RQ4 | h18 | h14 | -1,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| RQ4 | h19 | h14 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| RQ4 | h20 | h14_nodoc | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 | 0,00 |
| RQ4 | h21 | h14_nodoc | 0,00 | +1,25 | +2,99 | -2,99 | -1,00 | +4,00 |
| RQ3 · com doc. | h7 | d1 | +21,00 | — | — | — | 0,00 | -4,00 |
| RQ3 | h8 | d1 | +3,00 | 0,00 | +4,48 | -1,49 | 0,00 | -5,00 |
| RQ3 | h10 | d1 | +13,00 | +1,25 | +2,99 | +4,48 | +1,00 | -1,00 |
| RQ4 · com doc. | h14 | h7 | -1,00 | — | — | — | +1,00 | +3,00 |
| RQ5 · com doc. | h14_nodoc | h8 | 0,00 | — | — | — | +1,00 | -1,00 |
| RQ5 · EHR | h14 | h8 | — | +1,25 | -1,49 | +5,97 | — | — |
| RQ2 | h5 | d1 | -1,00 | +1,25 | +5,97 | -2,99 | +2,00 | -6,00 |
| RQ2 | h6 | d1 | +3,00 | 0,00 | +4,48 | 0,00 | -1,00 | -7,00 |
| RQ2 | h9 | d1 | +4,00 | -1,25 | +5,97 | +1,49 | -2,00 | -2,00 |
