# P9.1 · Nove condições de Luna nas 6.675 perguntas

[Protocolo prévio](protocol.md) · [Matriz](../matrix.csv) · [Contrastes](../contrasts.csv) · [Coleta](../../../../research/priority9.py) · [Monitor](../../../../research/priority9_status.py)

A execução começou em 22 de dezembro de 2026. A verificação dos insumos e a simulação por banco passaram nas 35 bases com 309 previsões simuladas. O lote real usa uma pasta independente. A pontuação e o relatório dependem da conclusão da geração. As previsões dos estudos anteriores não entram neste lote.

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
