# Uma rodada com GPT-5.4 mini nos cinco conjuntos

[Protocolo](protocol.md) · [Ambiente](environment.txt) · [Entradas verificadas](preflight.sha256) · [Análise e limitações](../../docs/resultado-segundo-modelo.md)

O commit `aec60f6` registrou o plano e o lançador antes da primeira chamada. O commit de publicação inclui a pontuação, a exportação e as tabelas. Mantivemos os módulos do agente, vinculação, D.1 e estudos anteriores intactos. O segundo modelo usa o identificador datado `gpt-5.4-mini-2026-03-17`. A referência Luna R1 é C.3r no desenvolvimento e C.3 nos testes externos. O controle simples adiciona COLLATE NOCASE aos locais elegíveis do SQL bruto.

## Reconstruir os resultados sem API

Da raiz, com Python 3.12+, execute os verificadores. O primeiro reconstrói as tabelas a partir dos resultados derivados e da série Luna, sem SQL ou modelo. O segundo confere a integridade dos arquivos públicos deste estudo.

```bash
python3 -m research.mini_tables
shasum -a 256 -c experiments/2026-12-20-mini/supplements.sha256
```

- [outcomes.csv](outcomes.csv) contém uma linha por conjunto e ordinal na ordem original, nunca na ordem de chegada. O ordinal começa em 1. Inclui os estados de C.3, D.1 e NOCASE, validação, custo e tempos. Os campos `edited_fields` e `ambiguous_fields` registram somente nomes de colunas públicas resolvidas, em minúsculas, separados por `|`. As colunas com prefixo `case_` só se aplicam à sensibilidade externa. `fallback` inclui qualquer uma das três políticas.
- [manifest.json](manifest.json) registra os hashes dos conjuntos privados de respostas e pontuações, o número de IDs distintos e o hash da exportação. Não inclui IDs, SQL, perguntas ou valores.
- [metrics.csv](metrics.csv), [paired.csv](paired.csv) e [usage.csv](usage.csv) usam uma rodada de cada gerador. Nas comparações, ganhos são erros do controle que viraram acertos na variante. Perdas são o inverso. Todos os contrastes de EX usam apenas respondíveis, incluindo as recusas indevidas no denominador. Custos de geração são contabilizados uma vez, com base nos tokens e nas [tarifas Standard](https://developers.openai.com/api/docs/models/gpt-5.4-mini) consultadas na coleta. A latência mede a chamada individual.
- [transitions.csv](transitions.csv) cruza os estados de D.1 no Luna R1 e no mini por tipo de pergunta sob o avaliador principal. Para obter as perdas e seus motivos, fixe `answerable=1` e `luna_d1=correct_sql` e some os demais estados do mini. Para os ganhos, inverta os papéis. Esta decomposição é descritiva.
- [intervals.csv](intervals.csv) compara o ganho do mini com a média das três rodadas clínicas do Luna. A diferença é calculada dentro de cada pergunta antes de agregar. Os percentis usam interpolação linear e reamostragem por família, preservando os dois modelos e todas as gerações. Inferência condicionada às rodadas observadas.

## Repetir a geração e a execução local

Requer o [ambiente de D.1](../../requirements-d1.txt) e os dados e artefatos privados originais de [D.1](../2026-12-19-d1/README.md), [transferência](../2026-12-19-transfer/README.md) e [VG-1](../2026-12-20-variability/README.md). O lançador confere as auditorias privadas congeladas contra hashes, o inventário dos bancos e a configuração. Uma instalação só com dados públicos não possui esses recibos. Para nova coleta independente com outras auditorias, versionar um novo protocolo e seus hashes. Não alterar os arquivos históricos.

Apenas `generate` faz chamadas pagas. Usar somente dados e provedor autorizados, conferir termos de uso e definir OPENAI_API_KEY no ambiente privado. A primeira centena integra a amostra. Conferir custo e modelo antes de prosseguir. O restante retoma pendências no mesmo diretório. Para retomar após interrupção, conservar o diretório, a configuração e os arquivos de previsão. O limite de chamadas se refere a respostas lógicas, com até três retentativas de transporte do SDK.

```bash
set -eu
umask 077
py=.venv/bin/python
mkdir -p runs
out=$(mktemp -d runs/mini.XXXXXXXX)
$py -m research.mini_generate audit --out "$out"
$py -m research.mini_generate generate --out "$out" --workers 16 --limit 100
$py -m research.mini_generate usage --out "$out"
```

```bash
$py -m research.mini_generate generate --out "$out" --workers 48 --limit 6275
$py -m research.mini_score --out "$out" --workers 8
$py -m research.mini_freeze --out "$out" --export "$out/export"
$py -m research.mini_tables --study "$out/export" --write
```

Na coleta original a pontuação começou durante a geração em um segundo processo, com `--follow 1800`. Para pontuar respostas existentes, começar em `mini_score`, com a pasta original e um destino inédito de exportação. A pontuação usa oito trabalhadores, mantém limites de 30 e 60 segundos e compartilha resultados para SQL idêntico dentro de cada pergunta. O avaliador externo histórico exige o identificador do Luna. O adaptador do mini verifica a identidade real e aplica as mesmas regras de execução, normalização e comparação com testes de paridade. Carga local pode afetar falhas e tempos. Uma nova coleta pode produzir respostas diferentes.
