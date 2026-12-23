# Voto entre gerações · regra congelada antes da confirmação

**Congelado em 22 de dezembro de 2026**, com a pontuação da P9.1 em curso. Os acertos de MIMIC-III, SIHRD9 e Spider nessa rodada não foram consultados. O commit deste arquivo registra a data. Custo de API: zero.

## Pergunta

RQ4. Quando várias configurações já geraram SQL para a mesma pergunta, escolher o resultado mais frequente acerta mais do que confiar em uma só?

## Regra

Código em [vote.py](../../../healthbench_lab/vote.py). A escolha usa apenas as linhas devolvidas por cada consulta.

| Item | Definição |
|---|---|
| Ordem nos três EHR | H.10, D.1, H.8, H.7, H.14 sem indução |
| Ordem em SIHRD9, Spider e BIRD | H.10 sem documentação, D.1, H.8 |
| Mesmo resultado | Mesmo conjunto de linhas, com repetições e ordem das colunas. A ordem das linhas não conta. Números iguais em nove algarismos significativos. Texto idêntico |
| Falha | Saída inválida, erro ou mais de 10 segundos. Não vota |
| Recusa | Vale um voto |
| Vencedor | Resultado com mais votos. No empate, o primeiro da ordem |
| Todas falham | Fica a primeira da ordem |

Nenhuma configuração desta lista recebe dicionário externo em SIHRD9, Spider ou BIRD. Nos três EHR não existe dicionário.

## Avaliação

A escolha é gravada antes de ler qualquer acerto. Como o vencedor é sempre uma consulta já pontuada, o acerto dele é o que a P9.1 registrou.

- **Confirmação:** MIMIC-III, SIHRD9 e Spider.
- **Exploratórios:** BIRD, MIMIC-IV e eICU. Acertos parciais deles foram consultados em 22 de dezembro, antes desta regra, com a normalização dos avaliadores. Eles motivaram a hipótese e não a confirmam.
- **Controles:** a primeira da ordem (H.10) e D.1.
- **Medida principal:** diferença de EX contra H.10, média de MIMIC-III e SIHRD9 com peso igual, intervalo de 95% com 10.000 reamostragens de famílias inteiras. O SIHRD9 não tem famílias identificadas e usa a pergunta como unidade.

## Decisão

O voto **fica** se o intervalo da medida principal ficar acima de zero e as recusas corretas no MIMIC-III não caírem mais de 1 ponto percentual. Caso contrário, **sai**. O resultado de Spider é relatado e não decide.

O voto usa de três a cinco gerações por pergunta. O artigo deve informar esse custo ao lado do ganho. Esta comparação não separa a diversidade entre configurações do efeito de sortear mais vezes a mesma.
