# H.12 | Revisão seletiva de predicados sobre H.10

[Protocolo](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Ativação](routes.csv) · [Decisões](decisions.csv) · [Conflitos](issues.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

**H.12 acertou 351 das 514 perguntas respondíveis (68,29%).** Foram seis ganhos e uma perda em relação à H.10 (346 acertos). Os seis ganhos vieram da mesma definição documental de data de competência no SIHRD9. Fora dele, o total caiu de 282 para 281 em 414 respondíveis. Este resultado de desenvolvimento não demonstra ganho generalizável entre esquemas.

## Intervenção e controles

A [implementação](../../healthbench/h12.py) parte de H.10. Na avaliação usamos os 518 SQLs e as 82 abstenções brutas de [H.10](../2026-12-21-h10/README.md), com as mesmas entradas recuperadas. A seleção é local, anterior ao pedido de revisão. Usamos sinais temporais de H.2 com predicados ou papéis temporais concorrentes e, nos demais casos, sinais de filtros complexos como intervalos, disjunção e negação. As decisões não usam a saída de H.11 nem resultados do avaliador.

A revisão pode propor uma correção de tempo ou população com citação da pergunta ou da documentação. Não pode mudar a decisão de responder. O agente confere citação, vínculo do campo e estrutura do SQL. Compara a raiz e cada SELECT no dialeto original, retirando WHERE, HAVING e QUALIFY. Assim, preserva as colunas na ordem original, expressões de saída, aliases, agregações, DISTINCT, junções, agrupamento, ordenação e limites. Pode corrigir, por exemplo, um filtro dentro de EXISTS sem mudar a saída booleana. Uma violação mantém o rascunho. A validação de grafia de D.1 e a execução limitada continuam após essa decisão.

## Resultados por conjunto

Cada amostra inclui 100 perguntas. A tabela mostra acertos nas respondíveis. Abstenções indevidas e falhas permanecem no denominador de EX. Ganhos e perdas comparam H.12 a H.10, o controle primário.

| Conjunto | D.1 | H.10 | H.11 | H.12 | Ganhos / perdas | Revisões | EX H.12 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 51 | 64 | 69 | 70/100 | 6 / 0 | 76 | 70,00% |
| Spider | 79 | 80 | 79 | 80/100 | 0 / 0 | 44 | 80,00% |
| BIRD Mini-Dev | 55 | 54 | 53 | 53/100 | 0 / 1 | 89 | 53,00% |
| EHRSQL 2024 · MIMIC-IV | 63 | 64 | 62 | 64/80 | 0 / 0 | 76 | 80,00% |
| EHRSQL · eICU | 40 | 42 | 37 | 42/67 | 0 / 0 | 63 | 62,69% |
| EHRSQL · MIMIC-III | 39 | 42 | 37 | 42/67 | 0 / 0 | 72 | 62,69% |
| Total | 327 | 346 | 337 | 351/514 | 6 / 1 | 420 | 68,29% |

Nenhum contraste primário atingiu 5% após Holm nos seis testes bilaterais exatos de McNemar (SIHRD9 com p ajustado de 0,1875 e demais com 1). As 600 perguntas foram reutilizadas durante o desenvolvimento e há dependência entre famílias. Uma revisão por caso ativo não mede a variabilidade em outras gerações. EX indica concordância com o avaliador e não garante equivalência semântica.

- **SIHRD9.** Foram 69 correspondências exatas e uma aceita com colunas extras. H.10 teve 63 exatas e H.11 teve 69. Nas 11 falhas iniciais da série F, H.12 recuperou quatro, H.11 três e H.10 uma. No recorte distinto dos seis casos de competência estudados desde H.7, H.12 e H.11 acertaram quatro. A definição ausente nos outros dois continuou fora do contexto. H.2 e H.3 ainda lideram nesse banco com 87 e 86 aceites, respectivamente.
- **BIRD.** Na única regressão, o revisor interpretou uma referência temporal à escala de medição como condição para separar registros por data. Essa divisão mudou o resultado aceito anteriormente. Verificar a presença da citação não basta para validar a interpretação.
- **EHRSQL.** Nos três esquemas sem dicionário externo, H.12 manteve os mesmos 148 acertos em 214 respondíveis de H.10. H.11 havia obtido 136. Nas 86 irrespondíveis, H.12 e H.10 recusaram 68 e tentaram 18. H.11 recusou 74 e tentou 12.
- **Demais indicadores.** O CM-DAVINT médio ficou em 36,85%, igual ao da H.10. Houve 14 abstenções indevidas e seis falhas, também iguais à H.10.

## O que explica as mudanças

| Decisão inicial | Perguntas | Alterações aceitas | Ganhos / perdas vs. H.10 |
|---|---:|---:|---:|
| Sinal temporal | 297 | 25 | 6 / 1 |
| Filtro complexo | 123 | 5 | 0 / 0 |
| Consulta simples | 97 | 0 | 0 / 0 |
| Abstenção original | 82 | 0 | 0 / 0 |
| SQL não analisável | 1 | 0 | 0 / 0 |

Das 420 revisões novas com o Luna, 386 mantiveram a resposta e 30 alteraram o SQL. Duas propostas foram bloqueadas pela proteção estrutural, uma por citação e outra pelo vínculo do campo. Nos 570 casos sem alteração, inclusive os 180 dispensados da revisão, o resultado da avaliação e o CM permaneceram iguais.

O motivo de ativação pode diferir do conflito apontado pelo modelo. Entre as 30 mudanças aceitas, 26 foram classificadas como temporais e quatro como filtros. As oito alterações com citação documental produziram seis ganhos e nenhuma perda. As 22 com citação da pergunta produziram uma perda e nenhum ganho. Esse recorte é exploratório.

Frente à [H.11](../2026-12-21-h11/README.md), a H.12 teve 20 ganhos e seis perdas nas respondíveis. Recuperou os 19 acertos que H.11 havia perdido em relação à H.10, incluindo as 11 regressões de saída. Conservou cinco dos dez ganhos da H.11. A nova seleção, a restrição a predicados, a proteção estrutural e as novas chamadas mudaram juntas. Não é possível atribuir o efeito a uma única dessas mudanças.

## Outros controles

A tabela reúne os controles com cobertura nos seis conjuntos. Os [133 contrastes por conjunto](contrasts.csv) também incluem controles parciais. Os controles históricos usam outras gerações iniciais, exceto H.10 e H.11.

| Controle | Acertos / 514 | Ganhos / perdas da H.12 | Recusas corretas / 86 |
|---|---:|---:|---:|
| C.3 | 313 | 58 / 20 | 68 |
| D.1 | 327 | 48 / 24 | 67 |
| F.3 | 276 | 100 / 25 | 71 |
| H.1 | 290 | 92 / 31 | 71 |
| H.2 | 297 | 90 / 36 | 73 |
| H.2r | 293 | 89 / 31 | 71 |
| H.3 | 294 | 89 / 32 | 71 |
| H.4 | 332 | 47 / 28 | 65 |
| H.5 | 325 | 45 / 19 | 69 |
| H.6 | 325 | 46 / 20 | 71 |
| H.7 | 343 | 31 / 23 | 69 |
| H.8 | 327 | 44 / 20 | 64 |
| H.9 | 331 | 42 / 22 | 65 |
| H.10 | 346 | 6 / 1 | 68 |
| H.11 | 337 | 20 / 6 | 74 |

## Consumo

As 420 chamadas de revisão custaram US$ 0,1687 pelos tokens registrados às tarifas históricas. A H.11 teve 600 chamadas de revisão e US$ 0,2807. São 30% menos chamadas e 39,9% menos custo de revisão. Somando os US$ 0,3269 históricos da geração H.10, as duas etapas representam US$ 0,4956 sem a indução do catálogo, a documentação ou o processamento local. A mediana das chamadas ativas foi 2,07 s e o percentil 95 foi 4,88 s. A soma retrospectiva das latências de geração e revisão por pergunta teve mediana de 5,78 s e percentil 95 de 14,95 s.

## Conferência e reprodução

O verificador `python3 -S -m research.h12_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6 e H.10. Somente `generate` usa a API paga neste fluxo com os rascunhos congelados. São enviados a pergunta, o esquema, o SQL inicial dos casos ativos, o dialeto, o relógio e os candidatos quando disponíveis, além das entradas recuperadas com seus tipos de evidência. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h12-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --out "$out")
python -m research.h12 prepare "${args[@]}"
python -m research.h12 generate "${args[@]}"
python -m research.h12 score "${args[@]}"
python -m research.h12_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.

### Registro operacional

A primeira pontuação parou porque o avaliador SQLite exigia metadados de uso mesmo para decisões locais. Preservamos o manifesto e os 509 resultados parciais em área privada. A correção no adaptador informa tempo de revisão zero, uso vazio e ausência de modelo nos casos dispensados. O SHA-256 inicial de `research/h12_score.py` era `3dabef43ab8724edf7c4b638a71ff889d2685cce1515f49df8ece2de1b14d0c3`. A versão final consta em `receipts.json`. Reavaliamos todas as 600 saídas congeladas, sem repetir chamadas. Nos 509 pares disponíveis para comparação, somente tempos de execução variaram.
