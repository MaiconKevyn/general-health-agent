# RQ1 · Candidatos, instruções de saída e validação local

## Decisão de desenvolvimento

**Manter as instruções de saída e a validação local na candidata.** A evidência para a busca de candidatos é inconclusiva porque o ganho nas respondíveis veio com mais tentativas nas irrespondíveis. Conferir a contribuição na configuração final com CPT.NOVAL e CPT.NOGROUND. Não alterar a D.1 congelada nem adotar uma política diferente por conjunto.

| Intervenção | Acertos em saúde, antes → depois (314) | Ganhos / perdas | Média Δ EX em saúde | Sem SIHRD9 | Recusas corretas (86) |
|---|---:|---:|---:|---:|---:|
| B − A · recuperar valores | 146 → 155 | 21 / 12 | +2,69 pp | +2,92 pp | 74 → 63 |
| C.3 − B · instruções | 155 → 188 | 46 / 13 | +11,90 pp | +17,20 pp | 63 → 68 |
| D.1 − C.3 bruto · grafia | 188 → 193 | 6 / 1 | +1,56 pp | +2,08 pp | 67 → 67 |

Cada banco tem peso igual nas médias. As contagens agrupam perguntas. Nos seis conjuntos, D.1 passou de 320/514 (62,26%) para 327/514 (63,62%), com oito ganhos e uma perda. Em saúde, de 188/314 (59,87%) para 193/314 (61,46%). A diferença agrupada de +1,59 pp em saúde difere da média de +1,56 pp. As 19 tentativas nas 86 irrespondíveis não mudaram. Nenhuma chamada extra ao modelo para validar a grafia.

| Conjunto | Respondíveis | A | B | C.3 inicial | C.3 de entrada de D.1 | D.1 | Ganhos / perdas de D.1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 53 | 55 | 51 | 51 | 51 | 0 / 0 |
| MIMIC-IV | 80 | 36 | 43 | 58 | 58 | 63 | 6 / 1 |
| eICU | 67 | 34 | 32 | 40 | 40 | 40 | 0 / 0 |
| MIMIC-III | 67 | 23 | 25 | 39 | 39 | 39 | 0 / 0 |
| Spider | 100 | 78 | 79 | 80 | 79 | 79 | 0 / 0 |
| BIRD | 100 | 47 | 49 | 45 | 53 | 55 | 2 / 0 |

**Instruções.** C.3 ganhou 15 acertos líquidos no MIMIC-IV, oito no eICU e 14 no MIMIC-III. Perdeu quatro no SIHRD9 e quatro no BIRD, com saldo de +1 no Spider. Em saúde, recuperou seis recusas corretas e perdeu uma. O contraste mede o pacote de instruções com gerações independentes. O efeito individual da projeção ou do ranking não pode ser lido nessa linha.

**Candidatos.** B perdeu duas recusas líquidas no MIMIC-IV, três no eICU e seis no MIMIC-III. Assim, os nove acertos líquidos em saúde vieram com 11 tentativas indevidas adicionais. Nas 23 perguntas do SIHRD9 com candidatos, A acertou oito e B acertou nove (dois ganhos e uma perda). Nas outras 77, A acertou 45 e B acertou 46 (também dois ganhos e uma perda). Nesse segundo grupo o conteúdo dos pedidos coincidiu. A diferença total de dois acertos não pode ser atribuída integralmente à recuperação.

**Grafia.** D.1 editou 12 previsões no MIMIC-IV, quatro no eICU e 11 no MIMIC-III. Nos dois últimos, a normalização original converte o SQL em minúsculas. A [sensibilidade separada](../../2026-12-19-d1-transfer/protocol.md) preserva a caixa ASCII de literais conferidos, com retorno ao SQL principal em dois casos do eICU e seis do MIMIC-III entre as respondíveis. Nesse diagnóstico, o eICU passou de 39 para 40 e o MIMIC-III de 31 para 39, ambos em 67, sem perdas. Os resultados oficiais desses conjuntos continuam 40 → 40 e 39 → 39.

### SIHRD9 · Sensibilidade à projeção

| Comparação | EX antes → depois | Ganhos / perdas | Projeção estrita | Ganhos / perdas estritos |
|---|---:|---:|---:|---:|
| B − A | 53 → 55 | 4 / 2 | 50 → 52 | 5 / 3 |
| C.3 − B | 55 → 51 | 4 / 8 | 52 → 51 | 5 / 6 |
| D.1 − C.3 | 51 → 51 | 0 / 0 | 51 → 51 | 0 / 0 |

A e B tiveram três aceitações cada com colunas extras. Em C.3 e D.1, as 51 aceitações foram estritas, com 47 divergências, uma recusa indevida e um limite de tempo. O validador pulou 72 previsões e manteve as outras 28. Não houve edição que permitisse testar o benefício de corrigir a grafia nesse recorte. O acesso restrito aos vocabulários e o analisador SQLite do validador limitam a interpretação.

## Protocolo para completar o SIHRD9

Base `2674d58`, Luna, uma passagem nas 100 posições de desenvolvimento registradas. Reutilizar a geração histórica de C.3 e sua validação D.1 após conferir os recibos. Coletar apenas A e B no SIHRD9 v3.2, no executor R1 com 12 chamadas simultâneas, no máximo 200 chamadas e orçamento estimado de US$ 0,25. Verificar cada pedido contra o esquema, a pergunta e os candidatos permitidos da preparação histórica. Manter modelo, adaptador DuckDB, formato e avaliação com séries locais. Nunca usar o resultado para selecionar tentativas.

Separar B − A (candidatos), C.3 − B (pacote de instruções) e D.1 − C.3 (grafia local sobre a mesma geração). Relatar EX, projeção estrita, ganhos, perdas, erros e recusas. Analisar separadamente as perguntas com candidatos em B. Onde não houver candidato, A e B enviam o mesmo texto em chamadas independentes. Comparar a média dos quatro deltas em saúde com a média dos três EHR e investigar quedas de recusas antes de manter um componente. A análise é exploratória.

A primeira conferência parou antes do envio de uma lista de candidatos com outra ordem das chaves JSON. Cinco pedidos já concluídos e idênticos foram preservados. Para B usamos a serialização de C.3 após conferir igualdade dos objetos, mantendo a ordem das listas e recusando diferenças de conteúdo. A comparação segue o contrato histórico de C.3.

## Origem e reprodução

- **Cinco conjuntos SQLite.** Usar os [controles históricos](../../2026-12-21-h456/controls.csv). Para C.3 − B, usar o primeiro C.3. Para D.1 − C.3 em MIMIC-IV, Spider e BIRD, usar C.3r, a geração efetivamente validada. Esse cuidado muda a referência no BIRD de 45 para 53 acertos e no Spider de 80 para 79. Os efeitos de etapas distintas não se somam.
- **SIHRD9.** O [importador antigo](../../../research/h456_controls.py) copiou D.1 em C.3. Recuperamos as 400 previsões e pontuações de origem da [transferência DuckDB](../../2026-12-20-sihrd9/README.md) para conferir hashes, modelo, posição, pergunta, SQL sem mudança e política de séries. O avaliador histórico reutiliza uma execução quando o SQL é idêntico. Só entram na análise as [100 posições fixas](../../2026-12-21-samples/samples.json), 25 por dificuldade. A P9.1 não entra na comparação.
- **Novas condições.** A recebe esquema e pergunta. B acrescenta candidatos de vocabulários públicos quando disponíveis. Mesmo adaptador de dialeto, formato e esquema de C.3. As instruções adicionais de C.3 tratam de entidade, saída, projeção, ranking e desempate. O validador de D.1 usa o espelho local dos vocabulários autorizados. O banco de internações, gabaritos, posições e metadados do avaliador ficam fora da geração. Não houve regra nova por banco.
- **Desfecho.** EX conta resultados aceitos entre respondíveis. A projeção estrita usa o modo `exato` do SIHRD9, que conserva o número de colunas e permite realinhamento e normalização. Erros, limites de tempo e recusas indevidas permanecem no denominador. Acerto de execução não garante equivalência semântica ou validade clínica.

[Desfechos SIHRD9 por posição](sihrd9.csv) · [Cobertura, falhas e recusas](rq1.csv) · [Contrastes e perdas](matrix.csv)

Na raiz, verificar sem APIs, bancos ou credenciais com `python3 -S -m research.component_ablation` e `python3 -S -m research.rq1_tables`. O segundo comando reconstrói as comparações, o diagnóstico de caixa e os estratos de candidatos.

Para auditar as entradas privadas, usar o ambiente da transferência, com as variáveis apontando para a pasta histórica de C.3, a pasta do diário R1, o repositório do avaliador e o snapshot autorizado. O [verificador](../../../research/rq1_sihrd9.py) confere as duas fases seladas, cruza os hashes dos pedidos de A e B com a preparação de C.3 e compara os desfechos públicos. Não gera SQL nem reexecuta consultas.

```sh
python -m research.rq1_sihrd9 --old "$historical" --run "$run" --source "$source_dir" --db "$db"
```

### Recibos da rodada

A e B tiveram 100 chamadas cada, com US$ 0,04196 e US$ 0,04494 estimados pelas tarifas do projeto e latência média de 4,60 e 4,84 s por chamada. Os 200 pedidos foram confirmados sem reenvios e pontuados localmente. O custo de geração de C.3 já havia sido contabilizado no lote de origem.

```text
200 calls, estimated USD 0.086905405
Protocol 3664b21fe71c8a68688fb05d4e2a3749abb146bec1af7f427d7650e663f42c0d
generation 0e9c6d0da5512ddf258e34751cc98c5588215cb39542f0661ca038922c30d143
scoring d050154fb333713dc540d4c110f086844e2089428a0896744f21afa6a4d95026
SIHRD9 ec5ba3723441532ee7c9786a9c11ac92382666fa831670e078a7e3dcc0a259f4
```
