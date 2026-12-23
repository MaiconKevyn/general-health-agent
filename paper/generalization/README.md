# Artigo principal

*How Much Can Text-to-SQL Agents Infer from Healthcare Databases? A Cross-Schema Study of Semantic Evidence, Provenance and Selective Revision*

[Manuscrito](main.tex) · [Referências](references.bib) · [Projeto](../../docs/projeto.md) · [Regras de edição](../../AGENTS.md#artigo)

**Rascunho.** O texto atual descreve a amostra de desenvolvimento de 600 perguntas. As tabelas integrais entram quando a pontuação da P9.1 fechar.

O original fica em `Solaris/Papers/Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization`. A pasta mantém o título antigo para não quebrar vínculos.

## De onde vem cada número

| Parte | Fonte |
|---|---|
| Tabela de desenvolvimento, controles de fonte, RQ1 e RQ2 | [results/outcomes/development.csv](../../results/outcomes/development.csv) e [results/contrasts.csv](../../results/contrasts.csv) |
| Decisões da revisão H.14 | [decisions.csv](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-h14/decisions.csv) |
| Séries integrais anteriores de D.1 | [MIMIC-IV](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1/metrics.csv) e [MIMIC-III](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-19-d1-transfer/metrics.csv) |
| Planejador com e sem dicionário, 400 perguntas do SIHRD9 | [metrics.csv](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/2026-12-21-semantics/metrics.csv) |
| Sondas locais e escolha entre consultas | [H.20](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/h20/README.md) e [H.21](https://github.com/MaiconKevyn/general-health-agent/blob/paper2-pre-reorganizacao/experiments/ablation/h21/README.md) |
| Trabalhos relacionados | [Literatura](../../docs/literatura.md) |

## Compilar

Requer Tectonic. Grava o PDF e o ZIP do Overleaf em `runs/paper/`.

```bash
python3 paper/build.py
```

## Antes de submeter

- Trocar a amostra pela população integral e reescrever a escolha da candidata.
- Declarar a versão do SQLite, o ruído entre gerações, o reuso dos conjuntos e as instruções ajustadas ao EHRSQL.
- Confirmar autores, afiliações, revisão humana, uso de IA, permissões de dados e aprovação ética.
- Rever formato e prazo na [chamada](https://2027.cbms-conference.org/call-for-papers).
