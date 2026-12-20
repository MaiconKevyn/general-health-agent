# Segundo modelo clínico e encerramento do estudo

**Histórico de planejamento.** A decisão posterior incluiu Spider e BIRD. Ver [protocolo final](../experiments/2026-12-20-mini/protocol.md) e [resultados medidos](resultado-segundo-modelo.md). Os valores abaixo continuam sendo as projeções clínicas originais.

Proposta de 20/12/2026, após a revisão científica. **Sem geração nova.** Os valores do Luna são históricos. Os do segundo modelo são estimativas. Esta proposta antecede o registro de execução, que deverá incluir o commit e os hashes dos arquivos efetivamente usados.

## Decisão

Recomendo uma rodada completa de `gpt-5.4-mini-2026-03-17` como último teste de sensibilidade. A versão datada facilita identificar o gerador. A [ficha oficial](https://developers.openai.com/api/docs/models/gpt-5.4-mini) documenta Chat Completions e saídas estruturadas, compatíveis com a requisição existente. Usar outra geração de modelos mantendo o provedor evita trocar o formato da chamada e o cliente. Dois modelos do mesmo provedor ainda limitam a generalização. O [GPT-6.1 Terra](https://developers.openai.com/api/docs/models/gpt-6.1-terra) é uma alternativa mais próxima do Luna na linha GPT-6, com custo superior nos mesmos volumes. Nenhuma dessas propriedades antecipa a acurácia.

A questão é se o ganho de validar a grafia persiste quando muda o gerador. Um modelo que já acerta a grafia pode deixar poucas oportunidades de correção. Por isso também mediremos quantas perguntas têm comparações elegíveis, quantas foram editadas e quantas ganharam ou perderam um acerto. O efeito externo nulo esperado decorre da normalização do SQL. Reencontrar esse zero verifica o avaliador e, isoladamente, fornece pouca informação sobre o modelo.

## Custo incremental

As [três rodadas do Luna](../experiments/2026-12-20-variability/usage.csv) somam 30.188.376 tokens de entrada, incluindo 10.188.101 em cache, e 6.768.058 de saída. A soma privada de `completion_tokens_details.reasoning_tokens` é 5.219.760 (R1, R2 e R3 com 1.738.445, 1.733.129 e 1.748.186). A média histórica do Luna pelas tarifas registradas foi US$ 1,99 por rodada.

Para o mini, a [tarifa Standard](https://developers.openai.com/api/docs/models/gpt-5.4-mini) em dólares por milhão de tokens é 0,75 na entrada, 0,075 na entrada em cache e 4,50 na saída. Em cada cenário multiplicamos os três volumes pelas respectivas tarifas, descontando o cache da entrada normal. Para estimar uma rodada dividimos o custo de três por três.

| Cenário de simulação | Cache igual ao histórico | Sem cache |
|---|---:|---:|
| Uma rodada com o volume de saída visível do Luna | US$ 7,58 | US$ 9,87 |
| Uma rodada com o volume de saída total do Luna | US$ 15,41 | US$ 17,70 |
| Três rodadas com o volume de saída total do Luna | US$ 46,22 | US$ 53,10 |

O mini usa esforço de raciocínio desativado por padrão. Manter os parâmetros omitidos como no Luna. O tamanho da resposta, a tokenização e o cache podem mudar. Nenhum cenário é um limite de cobrança. Sem cache e com o dobro da saída total histórica, uma rodada custaria US$ 27,85. Reservar US$ 20 para a rodada planejada. Conferir o uso após as primeiras 100 perguntas em ordem embaralhada, incluídas na amostra, e em blocos posteriores. Pausar se a projeção superar a reserva. Conferir o modelo e a tarifa antes de iniciar. Não alterar a escolha com base em acertos parciais.

## Protocolo proposto

1. Registrar em novo estudo os hashes de dados, ambiente, prompts, avaliadores e validação de [VG-1](../experiments/2026-12-20-variability/protocol.md), além da identificação do modelo solicitado e do plano estatístico. Conferir termos de uso, auditorias, relógios, inventário e correspondência das entradas. Usar diretório privado novo. Os scripts históricos de VG-1 verificam o modelo Luna e devem ser preservados.
2. Embaralhar com semente 20261221. Uma geração lógica C.3 por questão, sem evidência extra. Conservar esquema, recuperação de valores, formato, cliente, parâmetros padrão, limites e política de falhas. Retomar apenas pendências. Não converter erros do provedor em recusas. Conferir IDs, modelo retornado e completude antes de pontuar.
3. Aplicar D.1 e o controle simples NOCASE localmente à mesma previsão bruta. Reutilizar a pontuação de consultas efetivas idênticas no mesmo item. Manter falhas nos escores e separar reexecuções diagnósticas. O D.1 não altera abstenções.
4. Reportar por esquema o ganho em pontos percentuais, calculado como 100 vezes a diferença entre acertos recuperados e perdidos dividida por todas as respondíveis. O contraste primário é D.1 menos C.3 em MIMIC-IV. Nos dois esquemas externos manter a pontuação original e apresentar separadamente a sensibilidade à preservação de caixa da previsão com referências fixas. Registrar também custos, latência, falhas, cobertura, tentativas nas irrespondíveis e recusas indevidas.

| Partição | Respondíveis | Irrespondíveis | Chamadas | Ganho médio histórico do Luna em p.p. | Com caixa preservada |
|---|---:|---:|---:|---:|---:|
| MIMIC-IV, validação | 931 | 232 | 1.163 | +5,69 | Não se aplica |
| eICU, teste | 1.204 | 588 | 1.792 | 0,00 | +3,05 |
| MIMIC-III, teste | 1.198 | 588 | 1.786 | 0,00 | +6,07 |

Comparar a mudança por pergunta do mini à média das três mudanças da mesma pergunta no Luna. Reportar também o contraste com R1 isolada como sensibilidade à assimetria de rodadas. Para o ganho e a diferença de ganhos, usar bootstrap pareado por família dentro de cada esquema, com 10.000 reamostragens, semente 20261221, percentis 2,5 e 97,5 e peso por pergunta. Manter todos os modelos e rodadas de uma família juntos. Os intervalos são descritivos e condicionados às coletas. Um intervalo que inclui zero não prova equivalência. Uma rodada não estima a variabilidade do mini. Como as coletas não são simultâneas e os padrões de inferência diferem, a comparação é entre configurações observadas.

## Regra de parada e artigo

Encerrar o desenvolvimento de variantes agora. Encerrar a coleta após a rodada completa e auditada, mesmo com efeito nulo, negativo ou inconclusivo. Corrigir somente problemas de integridade documentados. Se a rodada for inviável por custo, acesso ou autorização, fechar o artigo com o Luna e explicitar a limitação. Não selecionar outro modelo pelo resultado. Reservar novas bases, modelos de outros provedores, repetição de contrafactuais e revisão clínica para estudos futuros.

No artigo, condensar a ablação de desenvolvimento para abrir espaço a uma tabela com três linhas, EX antes e depois de D.1, ganhos nos dois modelos e sensibilidade à caixa. Manter no suplemento os resultados por família, controle, custos e falhas. Restringir as conclusões de variabilidade, planejamento e robustez contrafactual ao Luna. Antes da [submissão ao CBMS](https://2027.cbms-conference.org/call-for-papers), concluir revisão humana, autoria e afiliações, ética e consentimento aplicáveis, licenças, declaração de IA, reprodução e paginação.
