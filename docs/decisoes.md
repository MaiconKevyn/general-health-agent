# Decisões

Uma entrada por decisão, da mais nova para a mais antiga: o que foi decidido, com que evidência e com que limite. O [diário completo até 22 de dezembro](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2) traz hipóteses e protocolos de cada estudo.

## 23 de dezembro de 2026 · Revisão da reorganização

A triagem e a P9.1 seguem separadas. Preservar os pedidos e as pastas das coletas. Conferir, sem novas chamadas, os seis pares de cada contraste da triagem, as populações da RQ3 e os selos da P9.1. A média que misturava três EHR sem dicionário ao contraste de origem foi retirada. Nesse contraste, SIHRD9 é o único conjunto de saúde aplicável. A conclusão científica sobre a origem continua em aberto.

A [confirmação do voto](protocolo.md#voto-congelado) tem três arquivos de escolhas verificados antes da análise. O controle secundário e as populações exploratórias permanecem separados da decisão. As famílias das perguntas respondíveis são obrigatórias nos três EHR. A exportação só prossegue com o diário íntegro e os resultados completos.

A [trilha de exploração](exploracao.md) recupera seleção de esquema e abstenção calibrada. G.1 usa o rascunho de D.1. A revisão após execução da triagem usa H.10. A próxima decisão científica aguarda o fechamento da P9.1. Nenhuma coleta adicional foi iniciada para esta revisão.

## 22 de dezembro de 2026

### Repositório reorganizado

Cada componente virou um campo da configuração. O código novo monta os mesmos pedidos da P9.1 e chega aos mesmos SQLs finais em 90.703 conferências, sem divergência. Os avaliadores novos repetiram 740 de 740 notas em MIMIC-IV, eICU e BIRD. Spider, MIMIC-III e SIHRD9 serão conferidos quando a pontuação fechar. Os estudos anteriores ficam na tag [`paper2-pre-reorganizacao`](https://github.com/MaiconKevyn/general-health-agent/tree/paper2-pre-reorganizacao).

### CPT.NONE não precisa de coleta

Sem nenhuma descrição, o catálogo fica vazio e o pedido é idêntico ao de D.1 nas 6.675 perguntas. O contraste das descrições induzidas passa a ser H.10 sem documentação contra D.1. **Efeito:** 300 chamadas a menos. Nos três EHR, H.7 e o rascunho sem indução também repetem o pedido de D.1, o que dá três gerações do mesmo pedido em 4.741 perguntas para medir o ruído.

### Regra de voto congelada antes da confirmação

Vota-se entre gerações já pagas, sem documentação externa. Resultados iguais somam votos, erros não votam, recusa vale um voto e empate segue uma ordem fixa. A [regra](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/vote/protocol.md) foi publicada antes de abrir as notas de MIMIC-III, SIHRD9 e Spider, que servem de confirmação. BIRD, MIMIC-IV e eICU são exploratórios, porque acertos parciais já tinham sido vistos.

As escolhas foram gravadas sem ler notas. Resumos SHA-256: MIMIC-III `12dee304…90185`, Spider `f70fe646…d0f48`. SIHRD9 `7a5cfb45…c1e6b0`. No SIHRD9, a primeira tentativa caiu por uma falha interna do DuckDB, sem gravar nada, e a repetição usou um processo em vez de dois. Das 1.127 consultas distintas, 82 não executaram e não votam. **Limite:** as escolhas de MIMIC-III e Spider usaram o SQLite 3.53.4 e as notas usam o 3.50.4.

### A versão do SQLite muda notas

Das 4.500 notas de BIRD na P9.1, 108 são erros por tempo no limite de 30 s. As duas consultas que examinei terminam em cerca de 1 s no SQLite 3.53.4. O limite atinge todas as condições, mas não necessariamente por igual. **Decisão:** manter a P9.1 como está, declarar a versão no artigo e gravá-la em toda coleta nova.

### RQ2 encerrada

Perfil das colunas (H.4 − D.1) ganhou 20 e perdeu 15 em saúde na amostra, com duas recusas corretas a menos. Fora da candidata. Cobertura de junções (F.4 − F.3) só foi medida no SIHRD9, com três ganhos e quatro perdas. Suspensa, sem as 500 gerações restantes.

### RQ1 na amostra

Instruções de saída somaram 33 acertos e cinco recusas corretas em saúde. Grafia somou cinco acertos, sem chamada extra. As duas ficam. Valores candidatos somaram nove acertos e perderam 11 recusas corretas. Em aberto até a medição sem valores. [Relatório](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/components/rq1.md).

### Revisão com citação fora da candidata

Sem dicionário, H.14 não mudou nenhum acerto em relação a H.10. Com dicionário, somou sete acertos no SIHRD9, mas não superou H.7, que apenas acrescenta o dicionário à base. O resultado negativo vai para o artigo.

### Alternativas descartadas

H.20 (sondas locais) não alterou nenhuma previsão em 40 revisões. H.21 (escolha entre duas consultas) somou um acerto em 314. Nenhuma entra na candidata.

## Coleta autorizada em 22 de dezembro de 2026, teto de US$ 1,20

Uma só coleta na amostra de 600 perguntas, com três configurações: `h10_nodoc`, `repair` e `cpt_noval`. As duas primeiras partem do mesmo rascunho.

| Contraste | Pergunta | Critério |
|---|---|---|
| `repair` − `h10_nodoc` | Erro, resultado vazio ou nulo ajudam a corrigir? | Mais acertos sem perder recusas |
| `h10_nodoc` − `cpt_noval` | Os valores compensam as recusas perdidas? | Triagem. Só a população integral decide |

**Custo.** 1.200 rascunhos, cerca de 60 induções e até 600 revisões. No máximo 1.860 chamadas, cerca de US$ 0,95 pelo gasto médio da P9.1. O plano estimava US$ 0,60 sem contar os rascunhos da candidata, que o executor novo precisa gerar de novo.
