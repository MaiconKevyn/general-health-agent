# Artigo principal · Generalização entre bancos de saúde

*How Much Can Text-to-SQL Agents Infer from Healthcare Databases? A Cross-Schema Study of Semantic Evidence, Provenance and Selective Revision*

[Manuscrito em inglês](main.tex) · [Referências](references.bib) · [Plano do CBMS 2027](../../docs/plano-cientifico-paper-2.md) · [Matriz v2](../../experiments/ablation/v2/README.md) · [Edição no Solaris](../../AGENTS.md#artigo-do-cbms-em-toda-mudança)

**Rascunho científico.** A Tabela I recupera os resultados históricos e a Tabela II apresenta os três controles medidos no mesmo conjunto de 600 perguntas. A [coleta integral de nove condições](../../experiments/ablation/v2/luna-full/README.md) terminou em 23/12/2026. A Tabela III registra os resultados desse lote em separado. A adjudicação independente e o teste em banco inédito são prospectivos. O texto permanece em preparação para revisão pelos autores.

O protocolo ativo usa 100 itens por conjunto e uma passagem por condição. A P9.1 é um estudo separado. Para conferir os 67 pares de condição e conjunto disponíveis entre 78 aplicáveis, rode `python3 -S -m research.component_ablation` e `python3 -S -m research.rq1_tables` na raiz.

## Origem das afirmações

| Parte | Base verificável | Limite |
|---|---|---|
| RQ2 · perfis e relações | [Taxas por braço](../../experiments/2026-12-21-h456/metrics.csv) e [efeitos por conjunto](../../experiments/ablation/components/matrix.csv) | A comparação de vínculos só existe no SIHRD9. As três implementações exploratórias de engenharia estão fora das tabelas do artigo. |
| Ablação por componente | [Matriz](../../experiments/ablation/components/matrix.csv) e [interações](../../experiments/ablation/components/interactions.csv) | Pares históricos e [200 gerações de A e B no SIHRD9](../../experiments/ablation/components/rq1.md), sem replicações |
| Trabalhos relacionados e comparação externa | [Revisão dirigida e links para as tabelas originais](../../docs/revisao-literatura-paper-2.md) e [BibTeX](references.bib) | Resultados publicados em protocolos diferentes. Os autores deste projeto não reexecutaram esses sistemas. |
| Discussão, séries históricas integrais | [D.1 em MIMIC-IV](../../experiments/2026-12-19-d1/metrics.csv), [D.1 em MIMIC-III](../../experiments/2026-12-19-d1-transfer/metrics.csv), [F.3 e F.6 no SIHRD9](../../experiments/2026-12-21-semantics/metrics.csv) e [pares](../../experiments/2026-12-21-semantics/contrasts.csv) | Resultados anteriores à P9.1. Separar acurácia global e EX, aceitação e projeção estrita. |
| Agente e Figura 1 | [Catálogo](../../healthbench/linking/semantic_catalog.py), [relações](../../healthbench/linking/relations.py), [geração](../../healthbench/h10.py), [revisão](../../healthbench/h14.py) e [restrições v2](../../research/paper2.py) | Exemplo de datas sintético. Uma ordem observada não estabelece a regra de um indicador. |
| Resumo, Tabela III e conclusão | [Métricas](../../experiments/ablation/v2/luna-full/metrics.csv), [pares](../../experiments/ablation/v2/luna-full/contrasts.csv), [médias e intervalo EHR](../../experiments/ablation/v2/luna-full/rq5.csv) e [custos](../../experiments/ablation/v2/luna-full/costs.csv) | P9.1, uma geração por condição em bases conhecidas. O intervalo por família não mede variação entre gerações. |
| Tabela I e resultados históricos | [Contagens](../../experiments/2026-12-21-h14/metrics.csv), [pares](../../experiments/2026-12-21-h14/contrasts.csv), [decisões](../../experiments/2026-12-21-h14/decisions.csv) e [origem das alterações](../../experiments/2026-12-21-h14/README.md#o-que-mudou) | Mesmas 600 perguntas de desenvolvimento. As métricas são específicas de cada conjunto. H.10 e H.14 compartilham rascunhos. |
| Fontes de evidência | [H.7 e H.8](../../experiments/2026-12-21-h78/README.md), [H.10](../../experiments/2026-12-21-h10/README.md), [SIHRD9](../../experiments/2026-12-20-sihrd9/README.md) | H.7 repete D.1 nos três EHR. SIHRD9 é o único esquema de saúde com dicionário externo nesta matriz. |
| População e sobreposição de famílias | [Inventário](../../experiments/ablation/v1/population.json) e [auditoria](../../experiments/2026-12-22-audit/development.csv) | O complemento também teve exposição. Registrar separadamente a primeira conexão com um banco inédito. |
| Tabela II, revisão e custos | [Resultados de desenvolvimento](../../experiments/ablation/v2/luna-sample/README.md), [controles](../../experiments/ablation/v2/luna-sample/metrics.csv), [contrastes](../../experiments/ablation/v2/luna-sample/contrasts.csv) e [revisões](../../experiments/ablation/v2/luna-sample/reviews.csv) | 1.200 previsões novas. Nas duas condições sem documentação, os três EHR reaproveitam os braços completos. |
| Verificação local de hipóteses | [Protocolo H.20](../../experiments/ablation/h20/protocol.md), [cobertura](../../experiments/ablation/h20/coverage.csv) e [comparações](../../experiments/ablation/h20/contrasts.csv) | Extensão com revisão adicional sobre saídas congeladas sem documentação. Prefixos locais podem enviesar a seleção. |
| Auditoria de candidatos | [250 opções](../../experiments/ablation/h20-audit/trials.csv), [cobertura e risco](../../experiments/ablation/h20-audit/coverage.csv) e [classificação](../../experiments/ablation/h20-audit/README.md) | Replay individual de cada troca. Alternativas identificadas pelo resultado não constituem acertos medidos da H.21. |
| Seleção de consultas completas | [Protocolo da H.21](../../experiments/ablation/h21/protocol.md), [contrastes](../../experiments/ablation/h21/contrasts.csv) e [cobertura](../../experiments/ablation/h21/coverage.csv) | SQLs e pontuações reaproveitados. As decisões do seletor são novas. A repetição de H.14 com custo comparável permanece pendente. |
| Análise integral proposta | [Contrastes](../../experiments/ablation/v2/contrasts.csv), [matriz](../../experiments/ablation/v2/matrix.csv) e [plano](../../docs/plano-cientifico-paper-2.md#plano-de-experimentos-para-o-cbms-2027) | As nove variantes prioritárias incluem todas as dependências de RQ3 e RQ5. |

## Edição e verificação

O título mudou após a revisão da literatura. O original mantém o caminho histórico no Solaris para preservar os vínculos de edição.

`Solaris/Papers/Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization`

Use a variável `solaris` do [AGENTS.md](../../AGENTS.md#artigo-do-cbms-em-toda-mudança) e compare o par de arquivos com o Git antes de editar. Preserve contribuições manuais nas duas cópias. Edite as referências em `references.bib`. No Overleaf, importe o ZIP como projeto e selecione `main.tex`. A compilação de referência usa Tectonic e BibTeX.

Na raiz, com o [ambiente do executor](../../experiments/ablation/runner-r1.md#preparação-e-simulação), estes testes leem o contrato de planejamento, o manuscrito e derivados públicos. Não exigem bancos, chave de API, geração, simulação ou nova pontuação.

```bash
python3 -S -m research.component_ablation
python3 -S -m research.h21_tables
python3 -S -m research.h20_audit
python3 -S -m research.h20_tables
python -m pytest -q tests/test_component_ablation.py tests/test_h20_tables.py tests/test_source_controls.py tests/test_generalization_paper.py tests/test_priority9_export.py tests/test_paper2.py::test_protocol_and_executable_contrasts
python3 paper/build.py --paper generalization --out runs/paper-generalization
for file in main.tex references.bib; do
  cmp "paper/generalization/$file" "$solaris/$file" || exit 1
  unzip -p runs/paper-generalization/overleaf.zip "$file" | cmp - "paper/generalization/$file" || exit 1
done
```

O comando de compilação grava `main.pdf` e `overleaf.zip` em `runs/paper-generalization/`. Confira visualmente as duas colunas, tabelas, figura, referências e paginação. O ZIP contém somente os dois fontes. O argumento `--paper generalization` seleciona explicitamente este manuscrito.

## Antes de submeter

- Atualizar resumo, resultados, discussão e conclusão a partir de estudos verificados. Identificar o commit, o modelo, a partição, os custos e as limitações de cada comparação. Conservar efeitos negativos.
- Confirmar os autores, afiliações, contatos, revisão humana e declaração de uso de IA. Documentar permissões sobre dados e processamento externo, aprovação institucional ou dispensa e consentimento quando aplicável. Não presumir aprovação.
- Rever originalidade, trilha, formato e prazo na [chamada](https://2027.cbms-conference.org/call-for-papers) e nas [instruções de submissão](https://2027.cbms-conference.org/copia-di-journal-special-issue). Restringir as conclusões às perguntas efetivamente avaliadas.
