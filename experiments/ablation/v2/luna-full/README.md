# P9.1 · Nove condições de Luna nas 6.675 perguntas

[Protocolo prévio](protocol.md) · [Matriz](../matrix.csv) · [Contrastes](../contrasts.csv) · [Coleta](../../../../research/priority9.py) · [Monitor](../../../../research/priority9_status.py)

**Concluída e auditada em 23 de dezembro de 2026.** As 48 combinações aplicáveis de variante e conjunto produziram 50.593 previsões e 50.593 pontuações. O diário passou no teste de integridade SQLite e na verificação dos dois selos. Reconstruímos as contagens, os custos e os 42 contrastes pareados em cada recorte. Nenhum resultado histórico entrou nesta execução.

[Métricas](metrics.csv) · [Ganhos, perdas e intervalos](contrasts.csv) · [Médias da RQ5](rq5.csv) · [Custo incremental e latência](costs.csv) · [Decisão científica](../../../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2)

## O que se manteve sem documentação?

Em saúde, H.14 sem descrições externas acertou 2.454 das 3.733 perguntas respondíveis. D.1 acertou 2.421. Os 204 ganhos e 171 perdas somam 33 acertos líquidos. A média das diferenças de EX com **peso igual por conjunto** foi +0,55 ponto percentual. A diferença foi +1,15 nos três conjuntos de prontuários, onde a H.14 já funcionava sem documentação. No SIHRD9, o saldo foi negativo.

| Conjunto | Respondíveis | D.1 | H.14 sem doc. | Ganhos | Perdas | Δ EX (p.p.) | IC 95% por grupo |
|---|---:|---:|---:|---:|---:|---:|---:|
| MIMIC-IV Demo | 931 | 712 | 724 | 47 | 35 | +1,29 | −0,45 a +3,01 |
| eICU | 1.204 | 702 | 702 | 64 | 64 | 0,00 | −1,89 a +1,91 |
| MIMIC-III | 1.198 | 746 | 772 | 74 | 48 | +2,17 | +0,15 a +4,27 |
| SIHRD9 | 400 | 261 | 256 | 19 | 24 | −1,25 | Descritivo |
| Spider | 1.034 | 800 | 809 | 25 | 16 | +0,87 | −0,30 a +2,21 |
| BIRD Mini-Dev | 500 | 231 | 233 | 43 | 41 | +0,40 | −2,51 a +3,43 |

A média em saúde foi −0,06 p.p. nas 600 posições de desenvolvimento desta rodada e +0,46 nas 6.075 restantes. A proporção de respondíveis na amostra varia entre conjuntos. Por isso a média integral usa os denominadores de cada conjunto completo. As 600 posições receberam gerações novas. O complemento inclui famílias conhecidas e não constitui um teste independente.

## Nove condições com Luna

EX e CM são médias por pergunta respondível, com 5.267 perguntas no total e 3.733 em saúde. As recusas corretas têm 1.408 irrespondíveis como denominador. Recusas indevidas e falhas em respondíveis contam contra EX. A última coluna mostra o custo incremental registrado, com rascunhos e preparação cobrados uma vez.

| Condição | EX geral | EX saúde | CM geral | Recusas corretas | Indevidas | Chamadas | US$ |
|---|---:|---:|---:|---:|---:|---:|---:|
| C.3 | 64,31% | 63,41% | 36,58% | 1.090 | 106 | 6.675 | 2,5016 |
| D.1 | 65,54% | 64,85% | 36,59% | 1.090 | 106 | 0 | 0 |
| H.7 | 67,34% | 66,54% | 36,82% | 1.102 | 105 | 6.675 | 2,2264 |
| H.8 | 66,17% | 65,42% | 36,39% | 1.105 | 136 | 6.675 | 3,2062 |
| H.10 | 67,38% | 67,02% | 36,37% | 1.137 | 153 | 6.675 | 3,3806 |
| H.14 | 67,51% | 67,21% | 36,37% | 1.137 | 153 | 944 | 0,3514 |
| H.10 sem documentação | 66,38% | 65,74% | 36,23% | 1.137 | 167 | 1.934 | 0,8377 |
| H.14 sem documentação | 66,38% | 65,74% | 36,23% | 1.137 | 167 | 403 | 0,1377 |
| H.14 sem indução | 67,29% | 66,94% | 36,53% | 1.090 | 119 | 7.150 | 2,3626 |

Nos três EHR, as duas linhas sem documentação usam os resultados correspondentes de H.10 e H.14 uma única vez. Não houve geração duplicada nessas seis células. H.7 repete o procedimento da D.1 nos EHR, com outra geração. D.1 depende de C.3 e cada revisão H.14 depende do respectivo H.10. A H.14 sem indução tem rascunho próprio. As 60 chamadas de preparação custaram US$ 0,0380.

**Recusas e falhas.** Contra D.1, H.14 sem documentação ganhou 87 e perdeu 40 recusas corretas. As tentativas nas irrespondíveis caíram de 318 para 271. Uma tentativa falhou em cada braço. Em saúde, as recusas indevidas subiram de 77 para 121. Nas 5.267 respondíveis, D.1 teve 75 erros de execução ou avaliação, H.14 teve 64 e H.14 sem documentação teve 71. CM compara componentes da consulta. EX mede concordância segundo o avaliador de cada conjunto. Nenhuma das duas métricas comprova equivalência semântica ou validade clínica.

## De onde veio o ganho no SIHRD9?

- **RQ3, troca de fonte.** Com apenas descrições induzidas, H.14 acertou 256/400, contra 312 com apenas o dicionário (11 ganhos e 67 perdas). A diferença caiu para −2 acertos no BIRD e −1 no Spider. No SIHRD9, acrescentar indução ao dicionário resultou em 311/400 (12 ganhos e 13 perdas). O resultado isolado não estabelece equivalência entre essas configurações.
- **RQ3, remoção do dicionário.** Mantendo a indução, disponibilizar o dicionário aumentou os acertos de 256 para 311 (64 ganhos e 9 perdas). Sob projeção estrita, os totais foram 254 e 303. O efeito de fornecer metadados no BIRD foi +5 (44 ganhos e 39 perdas), e no Spider foi zero (17 e 17).
- **Rascunho e revisão.** O dicionário levou H.10 de 256 para 304 acertos no SIHRD9 (57 ganhos e 9 perdas). H.14 ganhou mais sete sem perder acertos ao revisar esse rascunho. As 944 revisões da H.14 em todos os conjuntos renderam esses sete ganhos. As 403 revisões adicionais sem documentação nos três conjuntos documentados não alteraram acertos. A diferença entre efeitos da revisão foi +1,75 p.p. no SIHRD9 e zero no BIRD e no Spider. A regra de citação permaneceu fixa.
- **Controles.** C.3 e D.1 acertaram 261/400, sem discordâncias no desfecho. H.7 acertou 306 e H.8 acertou 257 (10 ganhos e 59 perdas de H.8 sobre H.7). A H.14 completa ganhou 64 e perdeu 14 contra D.1. Só o SIHRD9 tem dicionário externo em saúde. Idioma, dialeto e critérios de aceitação também diferem.

## Rastreabilidade e reprodução local

O lote começou em 22/12 às 17h51 e terminou em 23/12 às 03h03 (UTC−3). As duas pausas somaram 35min47s. Foram aproximadamente 1h47 de geração ativa e 6h49 de pontuação e relatório. A mediana por chamada confirmada foi 3,21 s e o percentil 95 foi 9,67 s. Houve 37.193 tentativas, 37.191 respostas confirmadas, dois reenvios e nenhuma pendência. O consumo estimado das respostas foi US$ 15,0422. A reserva de US$ 1,25 para as duas tentativas incertas cabe no teto de US$ 21. A cobrança dessas tentativas é desconhecida.

O [protocolo](protocol.md) identifica a base. A execução usou o coletor de `9f28c89` e as retomadas de `6cf9627` e `b8b7df3`. O resumo canônico tem assinatura `46bf2db0e8be45c13b2540ef8fc23b8e663df86ed8f42ca30c6316af26fbf2dc`. O diretório privado `runs/luna-priority9-20261222/real/` contém o diário `journal.sqlite` e o relatório `summary.json`. O [exportador](../../../../research/priority9_export.py) lê esses arquivos e os identificadores de grupos locais. Só publica contagens e estatísticas agregadas. Não executa as consultas geradas.

Na raiz, com o ambiente do executor, NumPy 2.5.5 e as fontes locais autorizadas, confira os quatro arquivos em uma pasta nova.

~~~bash
out=$(mktemp -d runs/p9-review.XXXXXXXX)
python -m research.priority9_export runs/luna-priority9-20261222/real runs/ablation-v1/confirmed "$out" &&
for f in metrics contrasts costs rq5; do
  cmp "$out/$f.csv" "experiments/ablation/v2/luna-full/$f.csv" || exit 1
done
~~~

Sem dados privados, rode `python -m pytest -q tests/test_priority9_export.py` para conferir partições, somas, pares, custo e a Tabela III. Os recortes `development` e `other` formam `full`. Em `metrics.csv`, `errors` cobre falhas em respondíveis. `errors_unanswerable` é um subconjunto de `attempted_unanswerable`. O campo `strict_sih` aplica o critério de projeção estrita apenas no SIHRD9.

Os intervalos exploratórios de 95% usam os percentis 2,5 e 97,5 de 10.000 reamostragens pareadas (NumPy, semente 20261223). Nos EHR, sorteamos com reposição a união das famílias normalizadas, aplicando o mesmo peso a uma família compartilhada pelos esquemas. O intervalo da média nos três EHR foi +0,15 a +2,17 p.p. No Spider e no BIRD, a unidade é o banco. O SIHRD9 não tem famílias comparáveis identificadas. Por isso a média dos quatro conjuntos fica descritiva. Os intervalos cobrem o recorte integral e não estimam a variação entre gerações. Não houve teste de superioridade.

Os testes offline anteriores à coleta cobriram os 35 bancos com 309 previsões simuladas. O lote real começou em uma pasta independente.

## Operação

A partir da raiz e do [ambiente v2](../README.md#execução-e-retomada), defina `src` e `db` conforme a [coleta de desenvolvimento](../luna-sample/README.md). O teste offline também exige os bancos autorizados.

```bash
umask 077
inputs=(--inventory "$PWD/runs/ablation-v1/confirmed/inventory.json" --source "$src" --db "$db")
test_run=$(mktemp -d "$PWD/runs/p9-simulation.XXXXXXXX")
python -m research.priority9 "${inputs[@]}" --out "$test_run" --scope per-db --max-calls 45000
python -S -m research.priority9_status "$test_run"
```

Para acompanhamento da coleta real, use apenas a leitura abaixo. O monitor não envia prompts nem mostra dados de pacientes. O contador de chamadas sem confirmação inclui pedidos em trânsito durante a coleta.

```bash
real="$PWD/runs/luna-priority9-20261222/real"
python -S -m research.priority9_status "$real"
```

O comando registrado da coleta paga é o seguinte. Use o mesmo destino e ambiente para retomar uma interrupção depois de investigar sua causa. Um segundo processo não pode assumir o diário enquanto o primeiro mantiver a trava de escrita. Um novo destino iniciaria outra repetição, fora do orçamento desta rodada.

```bash
python -m research.priority9 "${inputs[@]}" --out "$real" --scope full --max-calls 45000 --model gpt-6-luna
```

O agendador mantém no máximo 24 requisições ao provedor em trânsito, com acesso local serializado. O diário SQLite privado registra a intenção e a tentativa antes do envio, a resposta antes da previsão e a pontuação após o fechamento da geração. Uma tentativa sem confirmação bloqueia a retomada automática. O relatório final reside em `summary.json` na pasta do diário e separa desenvolvimento e complemento.

## Limite de gasto

O custo em dólares segue [os tokens e a tarifa padrão registrados](../../../../healthbench/score.py). O agendador soma as respostas já gravadas e reserva custo para cada pedido em trânsito. Para pedidos textuais com menos de 100.000 bytes serializados, a reserva de US$ 0,132 cobre 272 mil tokens de entrada à maior tarifa curta de gravação de cache e 128 mil de saída. Para cargas maiores reserva US$ 0,625 pelos limites de contexto e saída do [Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) e [tarifas longas](https://developers.openai.com/api/docs/pricing). A reserva é substituída pelo custo estimado ao receber a resposta. A concorrência pode cair perto do teto de US$ 21. O limite controla o consumo estimado desta execução, sem consultar a fatura ou o saldo da conta.

## Retomada após timeout

A coleta iniciada com o [executor original](https://github.com/MaiconKevyn/general-health-agent/blob/9f28c89336b340b1c2ec606aa2e1e75c848453e1/research/priority9.py) parou às 18h58 de 22 de dezembro (UTC−3) com uma única entrega incerta da H.10 sem documentação. O diário continha 23.228 tentativas, 23.227 respostas e 31.605 previsões. Uma cópia consistente e o diário passaram pela verificação de integridade com os mesmos 105.466 eventos. A retomada começou às 19h22 e a API confirmou a resposta ao único reenvio autorizado. A conferência posterior preservou os hashes de todos os eventos anteriores.

A opção `--resume-checkpoint` é exclusiva de uma autorização explícita para repetir um pedido pendente do executor original. Ela requer o resumo criptográfico privado do diário verificado antes do reenvio. O operador acrescenta essa opção e o resumo ao comando da coleta original, mantendo pasta, ambiente, dados, modelo e limites. O diário conserva a assinatura do executor original na configuração e grava a assinatura do executor de retomada em `recovery`. O transporte confere a identidade do pedido contra a intenção original. A opção não autoriza reenvio de outra etapa nem uma terceira tentativa. Em caso de nova interrupção, conferir o diário antes de tomar qualquer decisão.

A primeira tentativa pode ter gerado cobrança sem fornecer consumo. A reserva conservadora de US$ 0,625 fica dentro do teto original e aparece em `reserved_usd`. O campo `usd` soma apenas as respostas confirmadas. O monitor mostra tentativas em `attempts`, pedidos ainda pendentes em `unconfirmed` e tentativas anteriores sem resposta de uma etapa repetida em `historical_timeouts`. Ao fechar a geração, verificar uma tentativa excedente por reenvio registrado, uma resposta por intenção e nenhuma pendência. Não contar o reenvio como uma previsão ou repetição experimental adicional.

## Segunda retomada

Às 19h36 de 22 de dezembro (UTC−3), outra chamada excedeu o tempo de espera, desta vez durante a geração interna da H.14 sem indução. Havia 37.750 previsões, 27.755 tentativas e 27.753 respostas confirmadas. O diário e a cópia de segurança coincidiram nos 125.999 eventos. A coleta foi retomada às 19h48 com a mesma configuração e autorização explícita para até três reenvios adicionais no lote, incluindo a chamada pendente. A autorização anterior já havia sido usada uma vez.

A segunda retomada acrescenta `--resume-checkpoint` com o resumo privado do segundo diário verificado e `--timeout-retries 3` ao comando original. A autorização fica vinculada à assinatura do executor e ao estado verificado. O executor registra as tentativas na mesma base e mantém as respostas já confirmadas. O limite não é renovado ao reiniciar.

Após o pedido pendente, apenas `APITimeoutError` do provedor permite outro envio automático, sempre com a mesma requisição. Erros de outra natureza ou esgotamento dos limites interrompem a coleta. O saldo em `remaining_timeout_retries` é compartilhado pelos 24 trabalhadores. Cada reenvio consome uma tentativa e reserva US$ 0,625 pelo possível custo do envio sem confirmação. A reserva máxima conjunta é US$ 2,50 dentro do teto de US$ 21. O valor efetivamente cobrado pelas tentativas sem resposta permanece desconhecido. O monitor não soma a reserva ao gasto estimado das respostas confirmadas.
