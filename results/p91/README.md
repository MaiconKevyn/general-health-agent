# P9.1 · Nove condições nos seis conjuntos conhecidos

A execução de 22 e 23 de dezembro de 2026 usou Luna em 6.675 perguntas de 35 bancos. O [protocolo original](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/v2/luna-full/protocol.md) distingue origem das descrições (RQ3) e desempenho sem documentação externa (RQ5). Os [desfechos por posição](../outcomes/full.csv) também incluem controles locais e voto. As [decisões](../../docs/decisoes.md) seguem o critério de seleção de componentes.

## O que muda sem documentação

H.14 sem documentação e H.10 sem documentação tiveram o mesmo resultado de execução nas seis bases. Nos três EHR, H.14 já é a condição sem documentação. O ganho médio de EX sobre D.1 teve peso igual por conjunto.

| População de saúde | Respondíveis | Ganhos | Perdas | Diferença média |
|---|---:|---:|---:|---:|
| Posições de desenvolvimento da P9.1 | 314 | 19 | 19 | −0,06 p.p. |
| Demais posições | 3.419 | 185 | 152 | +0,46 p.p. |
| Integral | 3.733 | 204 | 171 | +0,55 p.p. |

Os denominadores por conjunto variam entre os recortes. Calcular a média sobre os quatro deltas integrais evita combinar médias com pesos incompatíveis. As 600 posições de desenvolvimento receberam gerações novas. A triagem usa as mesmas posições em outra coleta. As 6.075 restantes incluem famílias já exploradas.

No SIHRD9, com dicionário, o rascunho passou de 256 para 304 acertos em 400 e a revisão acrescentou sete acertos. Só o dicionário, sem indução, chegou a 312 após revisão. A diferença entre as fontes foi menor no BIRD (233 contra 235) e no Spider (809 contra 810). Apenas o SIHRD9 tem documentação em saúde. Nenhum conjunto documentado tem perguntas irrespondíveis.

## Como conferir

- [Métricas](metrics.csv) contém 48 células em cada recorte. EX e a similaridade estrutural CM usam as respondíveis, inclusive recusas indevidas e falhas. Tentativas em irrespondíveis incluem as que falham. O SIHRD9 admite colunas extras e também tem contagem estrita.
- [Contrastes](contrasts.csv) traz os 42 pares em cada recorte. [Médias da RQ5](rq5.csv) usa a reamostragem conjunta das famílias normalizadas dos três EHR, com a mesma multiplicidade nos diferentes esquemas. Foram 10.000 sorteios com semente 20261223. A diferença de +1,15 p.p. tem intervalo de 95% de +0,15 a +2,17. Spider e BIRD usam o banco como grupo. O resultado individual do SIHRD9 é descritivo.
- [Seleção de componentes](../effects.csv) reamostra famílias dentro de cada conjunto separadamente, com semente 20261222. Para os três EHR, a mesma média tem intervalo de +0,06 a +2,29. Nos quatro conjuntos, usando a pergunta como unidade no SIHRD9, o intervalo é de −0,61 a +1,71. Nenhum intervalo mede a variação entre gerações.
- [Custos e latência](costs.csv) conta chamadas incrementais, incluindo o catálogo uma vez. O tempo é por chamada confirmada. Duas tentativas expiraram antes de reenvios registrados. A estimativa dos tokens confirmados exclui eventual cobrança dessas tentativas.
- `python3 -S -m ablation.report` confere as tabelas gerais e o painel. `python -m pytest -q tests/test_p91_results.py` cruza os arquivos desta pasta com os desfechos da P9.1. Os quatro arquivos são idênticos aos do [relatório original com instruções de reprodução](https://github.com/MaiconKevyn/general-health-agent/tree/a2df9aac5ed7ea9b7911e19c12899955a020c825/experiments/ablation/v2/luna-full). Para reproduzir os intervalos conjuntos com os insumos privados, use o [exportador da mesma revisão](https://github.com/MaiconKevyn/general-health-agent/blob/a2df9aac5ed7ea9b7911e19c12899955a020c825/research/priority9_export.py) em uma cópia isolada desse commit.

Esses resultados medem concordância com a referência nas instâncias usadas. A transferência para uma nova instituição e a validade clínica permanecem em aberto.

Com os dados autorizados já disponíveis e o histórico completo do Git, o comando abaixo executa esse exportador em uma pasta temporária, sem rodar SQL ou chamar o modelo. Compara os quatro arquivos byte a byte. O verificador das escolhas de voto permanece fixado na revisão anterior à confirmação.

~~~bash
python -m ablation.frozen runs/luna-priority9-20261222/real --inventory runs/ablation-v1/confirmed
~~~
