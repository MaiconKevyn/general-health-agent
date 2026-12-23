# Guia do Paper 2 · Ablação por componente

[Matriz e fila de trabalho](../experiments/ablation/components/README.md) · [Plano científico](plano-cientifico-paper-2.md) · [Artigo](../paper/generalization/README.md) · [Literatura](revisao-literatura-paper-2.md#componentes-que-podemos-isolar)

[Protótipo interativo](painel-agente.html) · [Arquitetura e proposta de acompanhamento](acompanhamento-agente.md)

A aba Projeto organiza sete etapas. A aba Técnicas liga os artigos a cada etapa. Atualize o [painel no Solaris](../AGENTS.md#painel-do-projeto-durante-o-desenvolvimento) em cada marco com `python3 -S -m research.panel_sync` e verifique com `--check`. Confira a [decisão do catálogo](../experiments/ablation/components/catalog.md) com `python3 -S -m research.catalog_decision`. Para fechar uma etapa, registre a conclusão e o limite no diário, atualize o estado em `stages` no HTML e indique uma única próxima decisão até a última etapa. Arquitetura e Ablação mostram a H.14 e as comparações v2. Confira a correspondência com os derivados públicos usando `python -m pytest -q tests/test_trace_preview.py`. A fase de uma captura é histórica. A existência de código, a conclusão de uma rodada e o efeito medido têm significados diferentes.

Para conferir [valores e saída](../experiments/ablation/components/rq1.md), execute `python3 -S -m research.rq1_tables`. Use C.3r como entrada de D.1 em MIMIC-IV, Spider e BIRD. No SIHRD9 use o par auditado do lote original. Separe o efeito das instruções de saída e a análise de sensibilidade à caixa.

## Prioridade científica

O objetivo é combinar mecanismos de Text-to-SQL que melhorem a resposta em vários bancos de saúde com pouca configuração humana. O contraste principal usa a mesma política sem documentação contra D.1 em SIHRD9, MIMIC-IV, eICU e MIMIC-III. Spider e BIRD testam a extensão a outros domínios. Distinguir os efeitos da documentação, da indução e da revisão. Não personalizar o agente após identificar o banco.

## Como preparar uma comparação

1. Consulte [matrix.csv](../experiments/ablation/components/matrix.csv). Filtre por `family=v2`, componente e conjunto. Verifique se o contraste mede uma mudança isolada, um pacote ou a cadeia completa. Não conte duplicatas como replicações.
2. Fixe a [amostra histórica](../experiments/2026-12-21-samples/README.md) de 100 por conjunto, inclusive SIHRD9. Use Luna e uma única passagem por condição aplicável. A população integral pertence ao histórico. Os comandos de planejamento integral em v2 não selecionam a amostra.
3. Registre a hipótese, a diferença de código e entradas, o controle, a decisão prevista e o custo no [diário](plano-cientifico-paper-2.md#diário-de-decisões-do-paper-2). Versione mudanças com novo identificador. Para reuso, confira os hashes da fonte, posição, geração, parâmetros, avaliador e catálogo. Uma fonte retirada deve estar ausente desde a indexação.
4. Teste com exemplos sintéticos e confira os contratos de leitura. Não passe IDs, gabaritos, famílias ou dicas do avaliador ao agente. Para coleta, confirme autorização de dados, modelo, escopo e orçamento. Use um destino privado novo em `runs/`, retome somente pedidos pendentes identificados e salve decisões e uso a cada etapa.
5. Nos 514 itens respondíveis, reporte EX e pares ganhos e perdidos. Nas 86 irrespondíveis, publique recusas, tentativas e falhas. Separe custo de preparação, geração e revisão e registre latência e configuração humana. Publique efeitos por conjunto, média dos quatro de saúde e sensibilidade sem SIHRD9. Registre também o que piorou.
6. Congele uma configuração comum e compare-a aos controles simples com as mesmas fontes. Remova um mecanismo por vez. A validação em esquema inédito requer protocolo independente.

## Registro de experimentos

A partir da raiz, confira os derivados públicos com Python 3.12 ou superior. Não são necessários SDK, bancos, chaves ou geração.

```bash
python3 -S -m research.component_ablation
python3 -S -m research.tracking
python3 -S -m research.source_control_tables
```

O primeiro comando confere o [painel](../experiments/ablation/components/effects.md), a [matriz](../experiments/ablation/components/matrix.csv) e as [interações](../experiments/ablation/components/interactions.csv). O segundo valida o [registro histórico](../experiments/registro.csv) e seus [resultados](../experiments/resultados.csv). O terceiro confere os [controles de fonte](../experiments/ablation/v2/luna-sample/README.md). Só use `--write` no módulo de componentes ou no índice após revisar as entradas públicas. Confira o diff com `git diff` e execute os [testes](../tests/test_component_ablation.py).

As previsões, perguntas, logs, planos de consulta e bases ficam locais. Referencie o protocolo e os derivados anônimos na decisão. Atualize o manuscrito no Solaris e no Git conforme [instruções](../AGENTS.md).

## Histórico

Os manifestos protegidos continuam nos caminhos originais para validar os pares. O [piloto de custo R1](../experiments/history/luna-pilot-r1/README.md) estimava outro volume. A [P9.1](../experiments/ablation/v2/luna-full/README.md) tem orçamento e execução separados. Para ler seu estado local use `python3 -S -m research.priority9_status runs/luna-priority9-20261222/real`.

[Guia anterior e protocolos de reprodução](https://github.com/MaiconKevyn/general-health-agent/blob/0c93c964b98311ad4ae4073aa8f2abb0612358b8/docs/guia-experimentos-cbms.md) · [Primeiro artigo](../paper/README.md)
