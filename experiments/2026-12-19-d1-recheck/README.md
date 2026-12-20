# Reaplicação local de D.1 em eICU e MIMIC-III

[Protocolo da repetição](protocol.md) · [Primeiro estudo](../2026-12-19-d1-transfer/README.md) · [Resultados e interpretação](../../docs/reaplicacao-d1.md) · [Pares reproduzidos](reproduced/paired.csv) · [Diagnóstico por coluna](fields.csv)

O ponto de partida são as 3.578 previsões de C.3 do [teste de transferência](../2026-12-19-transfer/README.md). O objetivo é verificar a reprodução do processamento local. A geração do modelo e os dois bancos são os mesmos da análise anterior. Custo adicional de inferência de US$ 0. Nenhuma chamada ao provedor. Os custos que aparecem em [metrics.csv](reproduced/metrics.csv) são os da geração já contabilizada de C.3.

## Verificar sem dados nem credenciais

Na raiz do projeto, com Python 3.12 ou posterior, os comandos abaixo conferem as duas rodadas, inclusive intervalos e a tabela de campos.

```bash
python3 -m research.d1_recheck_tables
shasum -a 256 -c experiments/2026-12-19-d1-recheck/preflight.sha256
shasum -a 256 -c experiments/2026-12-19-d1-recheck/supplements.sha256
```

Os arquivos de protocolo e ambiente em `reproduced/` são cópias da primeira rodada que o exportador usa para identificar o método congelado. O [ambiente da repetição](environment.txt) e o protocolo complementar ficam um nível acima. A pontuação usou até dez trabalhadores. O diagnóstico das consultas editadas usou quatro e teve parte da execução simultânea à pontuação. A carga pode alterar a incidência de falhas sob o limite de 60 segundos. Não escolher o resultado mais favorável.

## Repetir com artefatos locais

Requer as dependências de requirements-d1.txt, as bases e os arquivos privados da [rodada externa](../2026-12-19-d1-transfer/README.md). Com o ambiente já instalado, crie pastas novas. A execução preservada usou `runs/d1-recheck-2026-12-19` e este diretório de estudo. Nenhum comando abaixo gera SQL por LLM.

```bash
(
  set -eu
  py=.venv/bin/python
  run=runs/d1-recheck-next
  dest=experiments/d1-recheck-next
  mkdir -m 700 "$run" "$dest"
  "$py" -m research.external_d1 --out "$run"
  "$py" -m research.external_d1_freeze --runs "$run" --study "$dest/reproduced"
  "$py" -m research.d1_recheck --runs "$run" --out "$dest/edits.csv"
  "$py" -m research.d1_recheck_tables --study "$dest" --export
)
```

## Leitura dos arquivos

- [reproduced/outcomes.csv](reproduced/outcomes.csv) contém os 3.578 pares segundo o protocolo congelado, incluindo o controle NOCASE. Os casos de SQL normalizado idêntico reaproveitam o resultado da mesma pergunta.
- [edits.csv](edits.csv) cobre toda consulta editada. O [diagnóstico](../../research/d1_recheck.py) confere IDs, grafia e identidade do SQL efetivo em todas as perguntas. Ele reexecuta somente as editadas, uma vez por instrução distinta em cada pergunta, em conexões de leitura novas. As colunas published, before e after registram, respectivamente, o resultado comum na avaliação original e os dois lados da sensibilidade. O gabarito vem da auditoria conferida na repetição. Não há linhas clínicas nem texto das perguntas.
- [fields.csv](fields.csv) agrupa cada pergunta uma vez pelo conjunto de campos alterados. O total edited é a soma de masked, unanswerable, gained, lost, kept e still_wrong. O primeiro grupo reúne as edições neutralizadas pela verificação conservadora do ano. O segundo registra tentativas em itens sem gabarito SQL. Os quatro últimos descrevem a transição de acerto na sensibilidade congelada. As colunas replay_gained e replay_lost apresentam a reexecução sem cache histórico.
- Para cada ganho congelado, contamos o formato encontrado ao reexecutar C.3. As classes são zero numérico escalar, ausência de linhas, apenas valores nulos, outros resultados ou falha. Um zero pode representar um booleano falso ou uma contagem. A anotação não certifica a interpretação clínica da pergunta.
