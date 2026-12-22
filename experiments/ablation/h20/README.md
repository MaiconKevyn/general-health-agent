# H.20 · Testar filtros concorrentes recupera acertos sem documentação?

[Protocolo](protocol.md) · [Componente](../../../research/h20.py) · [Executor](../../../research/h20_sample.py) · [Cobertura](coverage.csv) · [Acertos, CM e recusas](metrics.csv) · [Ganhos e perdas](contrasts.csv) · [Pares](paired.csv) · [Custo](usage.csv) · [Recibos](receipts.json)

**Nenhuma das 600 saídas mudou.** Os testes locais distinguiram quais linhas dois filtros selecionavam em 40 perguntas. Em 39 delas, o Luna manteve o SQL. Na outra, no SIHRD9, a frase citada pelo modelo não continha um termo distintivo para autorizar a troca. O agente preservou as outras 560 saídas sem revisão adicional.

## Comparação pareada de desenvolvimento

Uma repetição com GPT-6 Luna em 22 de dezembro de 2026. Cada conjunto tem 100 perguntas. A tabela mostra acertos de execução nas respondíveis, revisões adicionais e quantas dessas revisões incidiram em erros de H.14 sem documentação. G e P comparam a H.20 com a H.14 completa. Contra H.14 sem documentação houve zero ganhos e zero perdas em cada conjunto.

| Conjunto | Respondíveis | H.14 completa | H.14 sem doc. | H.20 | G / P | Revisões | Erros revisados |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 71 | 54 | 54 | 3 / 20 | 23 | 13 de 46 |
| MIMIC-IV | 80 | 64 | 64 | 64 | 0 / 0 | 1 | 0 de 16 |
| eICU | 67 | 42 | 42 | 42 | 0 / 0 | 6 | 0 de 25 |
| MIMIC-III | 67 | 42 | 42 | 42 | 0 / 0 | 2 | 0 de 25 |
| **Saúde** | **314** | **219** | **202** | **202** | **3 / 20** | **32** | **13 de 112** |
| Spider | 100 | 80 | 80 | 80 | 1 / 1 | 1 | 0 de 20 |
| BIRD | 100 | 54 | 49 | 49 | 5 / 10 | 7 | 3 de 51 |
| **Total** | **514** | **353** | **331** | **331** | **9 / 31** | **40** | **16 de 183** |

O contraste primário em saúde ficou em **64,33% contra 64,33%**. Com a documentação disponível, a H.14 completa atingiu 69,75%. Nos três EHR o braço completo já não tinha documentação. Os dois controles compartilham essas previsões. As 86 irrespondíveis pertencem aos EHR. As três condições tiveram 68 recusas corretas e 18 tentativas. A H.20 preserva recusas por construção.

No total, a H.20 teve EX de 64,40% e CM de 36,94%, contra 68,68% e 36,85% na H.14 completa. No SIHRD9 o critério mais estrito aceitou 53 consultas da H.20 e 70 da H.14 completa. A H.20 herdou seis falhas de execução e 13 recusas indevidas. Concordância com um avaliador não garante equivalência semântica.

## O que limitou a revisão

- **Cobertura.** A H.14 forneceu 250 alternativas. A gramática excluiu 54. Das 196 consultas em 99 perguntas, 103 não atingiram cinco correspondências para a alternativa, 38 não distinguiram ao menos cinco linhas e 55 qualificaram em 40 perguntas. Não houve falha nas sondas. O filtro isolado ignora junções e o prefixo pode excluir períodos ou populações relevantes.
- **Decisão.** Das 31 perguntas que a H.14 completa acertou e a H.20 errou, dez chegaram à revisão, nove no SIHRD9. O acionamento não demonstra que a alternativa correta estivesse entre as opções. Nos três EHR, nenhuma das 66 divergências com a referência chegou ao modelo para revisão adicional.
- **Diagnóstico posterior.** Aplicamos o vocabulário do validador à pergunta inteira. Em 12 das 40 revisões havia ao menos um termo da alternativa ausente do campo atual, considerando nomes e descrições induzidas. Só cinco dessas 12 eram erros, dois em saúde. As colunas `cue` e `errors_with_cue` medem essa sobreposição. Uma palavra distintiva não estabelece a intenção do usuário. Esse diagnóstico não orientou a coleta.
- **Decisão científica.** Manter H.20 como resultado exploratório fora dos 42 braços da v2. A ausência de edições limita as conclusões sobre o valor das sondas isoladamente. A cobertura e a regra de aceitação também restringem o procedimento. A amostra já orientou o desenvolvimento. Ver [diário do Paper 2](../../../docs/plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2).

## Custo e rastreabilidade

Reutilizamos as 600 saídas finais da [H.14 sem documentação](../v2/luna-sample/README.md), incluindo as 300 saídas históricas compartilhadas nos EHR. Validamos os artefatos completos anteriores para conferir a origem. Só os fatos declarados, observados e induzidos do braço restrito entram na H.20. O provedor recebeu o contexto descrito no protocolo, sem linhas das sondas, gabaritos ou identificadores. A filtragem não garante anonimização.

As 40 novas chamadas consumiram 23.683 tokens de entrada e 5.550 de saída. O custo incremental estimado pelas tarifas do projeto foi **US$ 0,005198**. A soma das latências foi 82,15 s na API e 5,29 s na preparação local dos casos, sem auditoria, carregamento global ou construção histórica do catálogo. Não houve nova inferência dos controles. Como todos os SQL e recusas permaneceram idênticos, os 600 resultados da avaliação foram reaproveitados depois de selar a geração. Não houve nova execução integral dos SQL finais.

## Conferência e retomada

O verificador público reconstitui as comparações por posição na amostra e confere hashes sem consultar banco ou API. Apenas a reprodução privada pode conferir as sondas e respostas originais.

```bash
python3 -S -m research.h20_tables
```

Para repetir o fluxo, use o [ambiente e os artefatos da coleta anterior](../v2/luna-sample/README.md#como-conferir). A simulação abaixo faz as consultas locais e simula as decisões do modelo. Use uma pasta inédita para cada repetição e mantenha o mesmo destino ao retomar.

```bash
set -e
umask 077
source .venv/bin/activate
base="$PWD/runs/sih-luna-Unl7NQXX"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$PWD/../../text-to-sql-chatbot" --db "$PWD/../../databases/sihrd9.duckdb"
      --base "$base" --inventory "$PWD/runs/ablation-v1/confirmed/inventory.json"
      --h10 "$PWD/runs/h10-luna-20261221" --h14 "$PWD/runs/h14-luna-20261221"
      --previous "$PWD/runs/paper2-controls-luna-20261222")
out=$(mktemp -d "$PWD/runs/h20-simulation-XXXXXXXX")
python -m research.h20_sample "${args[@]}" --out "$out"
```

A geração real usa outro destino e `--model gpt-6-luna`, com autorização de escopo, dados e custo. O diário privado da medição fica em `runs/h20-luna-20261222/journal.sqlite`. O executor registra as etapas, tentativas e decisões e bloqueia reenvio automático em caso de entrega incerta. Para reconstruir os derivados sem nova inferência, execute `python -m research.h20_tables --export runs/h20-luna-20261222`. A saída privada fica em `results/`. Revise apenas os CSV agregados ou por posição e o recibo antes de publicar.
