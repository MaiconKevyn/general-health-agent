# Artigo principal

*How Much Can Text-to-SQL Agents Infer from Healthcare Databases? A Cross-Schema Study of Semantic Evidence, Provenance and Selective Revision*

[Manuscrito](main.tex) · [Referências](references.bib) · [Projeto](../../docs/projeto.md) · [Regras de edição](../../AGENTS.md#artigo)

**Rascunho.** O texto distingue o desenvolvimento, a P9.1 integral e as medições integrais de componentes e da combinação contra D.1. A seleção dos componentes usa os quatro conjuntos de saúde. A confirmação do voto segue a regra própria.

O original fica em `Solaris/Papers/Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization`. A pasta mantém o título antigo para não quebrar vínculos.

## De onde vem cada número

| Parte | Fonte |
|---|---|
| Tabela de desenvolvimento, controles de fonte, RQ1 e RQ2 | [results/outcomes/development.csv](../../results/outcomes/development.csv) e [results/contrasts.csv](../../results/contrasts.csv) |
| Tabela III, resumo e RQ3/RQ5 | [Métricas](../../results/p91/metrics.csv), [contrastes](../../results/p91/contrasts.csv), [médias](../../results/p91/rq5.csv), [custos](../../results/p91/costs.csv) e [métodos dos intervalos](../../results/p91/README.md) |
| Critério de seleção, voto, correção e valores | [Efeitos](../../results/effects.csv), [comparações pareadas](../../results/contrasts.csv), desfechos da [triagem](../../results/outcomes/triage.csv) e da [população integral](../../results/outcomes/full-repair.csv) e [diário](../../docs/decisoes.md) |
| Seleção conjunta, rascunho e revisão | [Relatório](../../results/selection/README.md), [pares por pergunta](../../results/outcomes/selection.csv) e [custo incremental](../../results/selection/usage.csv) |
| Decisões da revisão H.14 | [decisions.csv](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-h14/decisions.csv) |
| Séries integrais anteriores de D.1 | [MIMIC-IV](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1/metrics.csv) e [MIMIC-III](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1-transfer/metrics.csv) |
| Planejador com e sem dicionário, 400 perguntas do SIHRD9 | [metrics.csv](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-semantics/metrics.csv) |
| Sondas locais e escolha entre consultas | [H.20](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/h20/README.md) e [H.21](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/h21/README.md) |
| Observação dinâmica sobre os pares da H.21 | [Protocolo](../../docs/investigation-v1.md) · [Triagem de investigação](../../results/investigation/README.md) |
| Reconstrução nas divergências da H.21 | [Protocolo](../../docs/investigation-v2.md) · [Triagem da terceira consulta](../../results/reconstruction/README.md) |
| Priorização de erros nas duas candidatas | [Protocolo](../../docs/investigation-v3a.md) · [Diagnósticos da fase A](../../results/detection/README.md) |
| Correção protegida sobre as prioridades congeladas | [Protocolo](../../docs/investigation-v3b.md) · [Resultados e controles da fase B](../../results/protection/README.md) |
| Trabalhos relacionados | [Literatura](../../docs/literatura.md) |

## Compilar

Requer Tectonic. Grava o PDF e o ZIP do Overleaf em `runs/paper/`.

```bash
python3 paper/build.py
```

## Antes de submeter

- Rever a interpretação do contraste com D.1 e detalhar as instruções ajustadas ao EHRSQL.
- Confirmar autores, afiliações, revisão humana, uso de IA, permissões de dados e aprovação ética.
- Rever formato e prazo na [chamada](https://2027.cbms-conference.org/call-for-papers).
