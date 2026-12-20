# CM-DAVINT v1 · análise retrospectiva

Plano registrado antes do cálculo, após conhecer EX. Base `9b11c86b8a8720f23f194766dfa89b1dca608acf`, ambiente de D.1 com sqlparse 0.6.1. Sem nova geração ou execução de SQL. A pergunta é se a ordenação descritiva por semelhança de componentes acompanha EX e se a validação local altera a métrica no mesmo SQL de origem. Sem hipótese confirmatória.

Usamos o [avaliador de DATASUSAnalytics](https://github.com/DAVINTLAB/DATASUSAnalytics/blob/c70858c879741760e0f32c3a7508a92876a628f1/agent/evaluation/metrics/component_matching.py) associado ao trabalho citado na seção 4.3 de [Fonseca et al.](https://doi.org/10.5753/sbbd.2026.249246). A referência bibliográfica não confirma uma implementação idêntica. Os pesos são SELECT 25%, FROM 20%, WHERE 20%, JOIN 15%, GROUP BY 10%, ORDER BY 5%, HAVING 3% e LIMIT 2%. Usamos a média do escore contínuo multiplicada por 100, sem aplicar o limiar de 0,8. Cláusulas ausentes dos dois lados podem receber crédito integral. A extração heurística pode ignorar operadores ou confundir estruturas aninhadas.

Congelamos as mesmas cinco partições e ordinais da [replicação](../2026-12-20-mini/README.md), com as referências originais antes do pós-processamento. Avaliamos A do Luna, C.3 e D.1 pareados do Luna R1 (C.3r no desenvolvimento) e C.3 e D.1 do Mini. São 4.867 respondíveis por configuração. Recusa indevida ou SQL vazio recebe zero. SQL com falha de execução ainda pode receber crédito estrutural. As 1.408 irrespondíveis não têm SQL de referência e ficam fora do CM. Erro declarado pelo avaliador interrompe o lote. Sem média entre bases, alterações de EX, uso na geração ou seleção de consultas. Reportar ganhos, perdas e empates de CM por pergunta entre C.3 e D.1. Os resultados não estabelecem equivalência semântica.

## Resultados

[CM por conjunto e configuração](metrics.csv) em 24.335 comparações, obtidas sobre 4.867 perguntas em cinco configurações. Na mesma geração, a passagem de C.3 para D.1 mudou o CM em apenas uma das 9.734 comparações pareadas. Foi um ganho do Luna no BIRD. No MIMIC-IV, 55 ganhos e uma perda de EX com Luna coexistiram com CM inalterado em todas as 931 perguntas. A EX em R1 passou de 71,75% a 77,55%. Veja as [métricas de execução](../2026-12-20-mini/metrics.csv).

| Conjunto | Respondíveis | Luna A | Luna C.3 | Luna D.1 | Mini C.3 | Mini D.1 |
|---|---:|---:|---:|---:|---:|---:|
| Spider dev | 1.034 | 48,32% | 47,56% | 47,56% | 47,19% | 47,19% |
| BIRD Mini-Dev | 500 | 39,15% | 37,95% | 37,97% | 37,51% | 37,51% |
| MIMIC-IV | 931 | 33,03% | 37,18% | 37,18% | 33,46% | 33,46% |
| eICU | 1.204 | 28,72% | 32,05% | 32,05% | 34,84% | 34,84% |
| MIMIC-III | 1.198 | 24,44% | 28,69% | 28,69% | 30,17% | 30,17% |

**Sensibilidade pós-hoc.** A comparação de cada referência consigo mesma resultou em 100% nos 4.867 itens. Na [análise alternativa](sensitivity.csv), removemos espaços e pontos e vírgulas finais dos dois SQLs. Isso alterou 1.135 das 24.335 pontuações, inclusive 154 do Luna D.1 no Spider, cuja média passou de 47,56% para 49,97%. A coluna `changed` conta alterações em relação ao texto original. Os resultados principais preservam a formatação original. Não usamos CM para decidir qual SQL executar ou se a resposta é correta.

## Comparação descritiva com o SBBD

| Spider dev | Perguntas | CM | EX |
|---|---|---:|---:|
| General Health Agent · Luna A | Inglês | 48,32% | 78,72% |
| General Health Agent · Luna D.1 (R1) | Inglês | 47,56% | 77,95% |
| [Fonseca et al., Tabela 3](https://sol.sbc.org.br/index.php/sbbd/article/view/43992/43755) · Qwen2.5-Coder-32B-Instruct | Português | 59,7% | 65,6% |

O Qwen selecionado teve as maiores médias de CM e EX no Spider dev entre os modelos do artigo. Além do idioma, mudam os modelos e os protocolos. Não confirmamos a mesma implementação de CM nem o mesmo tratamento da formatação. Os valores não estimam o efeito de trocar de agente. Para isolar esse efeito, seria necessário fixar perguntas, modelo, bancos, referências e avaliadores.

## Reprodução

No ambiente de D.1, a preparação obtém os três módulos do avaliador e verifica os hashes antes de carregá-los. O modo `--source` aceita um lote de desenvolvimento gerado por `healthbench.run` ou validado por D.1. A pontuação local não usa a API e não reexecuta consultas.

```bash
python -m pip install sqlparse==0.6.1
python -m healthbench.cm --prepare
python -m healthbench.cm --source runs/baseline-d1
```

Para reproduzir as cinco partições, são necessários os dados e as previsões privadas originais. O script usa o inventário de Mini e verifica os [hashes dos lotes](inputs.json). No desenvolvimento de Luna, o hash combina os SHA-256 dos arquivos em ordem de inventário. Nos demais lotes, cada linha inclui nome, espaço, SHA-256 e quebra de linha. Para D.1 externo, registramos neste estudo o hash dos arquivos validados e conferimos os SQLs brutos e IDs de resposta contra o lote C.3 original. O arquivo por pergunta fica em `runs/`. Use um destino novo.

```bash
python -m research.cm_study --out runs/cm-replay --workers 4 --sensitivity
cmp runs/cm-replay/metrics.csv experiments/2026-12-20-cm/metrics.csv
cmp runs/cm-replay/sensitivity.csv experiments/2026-12-20-cm/sensitivity.csv
```

O teste `python -m pytest -q tests/test_cm.py -m "not integration"` verifica os denominadores, o pareamento e os arquivos públicos sem exigir as previsões. O teste de integração usa o avaliador preparado com exemplos sintéticos.
