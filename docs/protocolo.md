# Protocolo

## Dados

| Conjunto | Perguntas | Respondíveis | Uso |
|---|---:|---:|---|
| MIMIC-IV demo (EHRSQL 2024, validação) | 1.163 | 931 | Saúde |
| eICU (EHRSQL, teste) | 1.792 | 1.204 | Saúde |
| MIMIC-III (EHRSQL, teste) | 1.786 | 1.198 | Saúde |
| SIHRD9 v3.2 | 400 | 400 | Saúde, único com dicionário |
| Spider (dev) | 1.034 | 1.034 | Controle geral |
| BIRD Mini-Dev | 500 | 500 | Controle geral |

A amostra de triagem tem 100 perguntas fixas por conjunto, sorteadas por resumo criptográfico antes das medições. Tudo já foi usado no desenvolvimento.

## Medidas

- **EX.** Respostas aceitas sobre as perguntas respondíveis. Falhas e recusas indevidas contam como erro. Cada conjunto usa o avaliador publicado.
- **Recusas corretas.** Sobre as perguntas sem resposta, sempre relatadas à parte.
- **Efeito em saúde.** Média das diferenças nos quatro conjuntos com peso igual. O intervalo de 95% reamostra famílias de perguntas inteiras, 10.000 vezes.

O avaliador de SIHRD9 aceita colunas extras. O tempo limite é 60 s em eICU e MIMIC-III e 30 s nos demais.

## Regra de decisão

1. **Triagem** nas 600 perguntas descarta o que claramente piora.
2. **Decisão** usa a população integral.
3. **Fica** se o intervalo do ganho médio em saúde ficar acima de zero e as recusas corretas não caírem mais de 1 ponto.
4. **Sai** se o intervalo incluir zero. Em dúvida, vence a versão mais simples.
5. A decisão entra em [decisoes.md](decisoes.md) com ganhos, perdas, recusas, custo e limite.

## O que o agente pode ver

- O agente nunca importa `evaluation/`. Um teste garante isso.
- Gabaritos, identificadores, famílias e notas nunca chegam à geração, à indução ou à revisão.
- Retirar uma fonte significa retirá-la antes de criar o índice.
- Só colunas de texto com poucos valores curtos fornecem valores. Chaves, identificadores, nomes e notas ficam de fora. No SIHRD9, só as tabelas de domínio públicas fornecem valores.

## Reprodutibilidade

- **SQLite 3.50.4.** A versão muda o resultado. Uma consulta do BIRD termina em 1 s na 3.53.4 e passa de 30 s na 3.50.4. O executor grava a versão e não mistura coletas de versões diferentes.
- `python -m ablation.replay` compara os pedidos do agente atual com os da P9.1, sem chamar o modelo.
- Duas gerações do mesmo pedido divergem. Na C.3 do BIRD foram 45 e 53 acertos em 100.

## Como rodar

1. Registrar em [decisoes.md](decisoes.md) a pergunta, o contraste, o critério e o custo.
2. Obter autorização para a coleta, com valor máximo.
3. Gerar. A coleta pode ser interrompida e retomada na mesma pasta.

```bash
.venv/bin/python -m ablation.run generate --configs h10_nodoc repair --model gpt-6-luna --max-usd 0.50 --source ../sihrd9-projeto --db ../sihrd9.duckdb --out runs/repair
```

4. Repetir o comando com `score` no lugar de `generate`, e depois com `publish --name repair --protocol docs/decisoes.md`.
5. Atualizar tabelas e painel.

```bash
python3 -S -m ablation.report --write
```

As pastas em `runs/` guardam perguntas e SQL e nunca vão para o Git.
