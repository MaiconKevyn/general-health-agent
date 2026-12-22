# H.18 | Validação dinâmica de cardinalidade após a geração de SQL

[Protocolo](protocol.md) · [Comparação agregada](overall.csv) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Sondagens](probes.csv) · [Rotas](routes.csv) · [Opções](options.csv) · [Decisões](decisions.csv) · [Edições](issues.csv) · [Consumo](usage.csv) · [Hashes](receipts.json) · [Diagnóstico posterior](diagnosis.csv)

**A H.18 manteve 599 respostas da H.14 e perdeu um acerto no SIHRD9.** Nenhum dos 161 erros da H.14 foi corrigido. A H.14 continua sendo a referência de EX. A sondagem conseguiu identificar repetições reais, mas a única edição aplicada mudou a unidade de contagem pedida.

## O que foi medido

A [H.18](../../healthbench/h18.py) aplica uma verificação local à saída da [H.14](../2026-12-21-h14/README.md) após a validação de grafia. Reutilizamos as 600 respostas anteriores do GPT-6 Luna e fizemos 25 novas chamadas de revisão ao mesmo modelo. Essa comparação mantém a geração inicial fixa. A H.15 também revisou as mesmas respostas, com opções estruturais mais amplas. H.16 e H.17 forneceram perfis antes de novas gerações, com e sem plano explícito, respectivamente.

A [sondagem](../../healthbench/linking/fanout.py) numera as linhas de cada fonte com `ROW_NUMBER()` antes de aplicar junções e filtros. Para cada alias, verifica se a contagem de ordinais não nulos excede a contagem distinta dentro de algum grupo. Nas listas simples, o grupo é a tupla projetada. A comparação precede ordenação e limite. Um resultado positivo indica que pelo menos uma linha de origem participou mais de uma vez. Uma categoria associada a diversos eventos satisfaz essa condição mesmo quando contar todos os eventos está correto.

O agente examina até três blocos elegíveis de duas a cinco tabelas físicas por pergunta, com orçamento de dois segundos por sondagem em leitura. Janelas, HAVING e diversos blocos complexos ficam fora da intervenção. Para cada pergunta, o agente oferece até cinco edições locais que passam pela reanálise da árvore sintática. São elas a substituição de uma junção interna por EXISTS, a contagem distinta de um campo ou chave e a eliminação de tuplas repetidas na projeção. A revisão escolhe zero ou uma edição. A validação local confere o índice e o trecho literal da pergunta, sem garantir que a interpretação do trecho esteja correta.

## Resultados em 100 perguntas por conjunto

EX usa todas as respondíveis, incluindo falhas e recusas indevidas. As colunas de variantes mostram acertos de execução. O SIHRD9 usa DuckDB e os demais usam SQLite.

| Conjunto | Respondíveis | D.1 | H.14 e H.15 | H.16 | H.17 | H.18 | EX H.18 | Ganhos / perdas vs. H.14 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 71 | 72 | 72 | 70 | 70,00% | 0 / 1 |
| Spider | 100 | 79 | 80 | 78 | 79 | 80 | 80,00% | 0 / 0 |
| BIRD Mini-Dev | 100 | 55 | 54 | 52 | 49 | 54 | 54,00% | 0 / 0 |
| EHRSQL 2024 · MIMIC-IV | 80 | 63 | 64 | 57 | 63 | 64 | 80,00% | 0 / 0 |
| EHRSQL · eICU | 67 | 40 | 42 | 42 | 42 | 42 | 62,69% | 0 / 0 |
| EHRSQL · MIMIC-III | 67 | 39 | 42 | 39 | 36 | 42 | 62,69% | 0 / 0 |
| **Total** | **514** | **327** | **353** | **340** | **341** | **352** | **68,48%** | **0 / 1** |

A H.18 ganhou 48 e perdeu 23 frente à D.1, ganhou 36 e perdeu 24 frente à H.16, ganhou 32 e perdeu 21 frente à H.17. As diferenças em relação a essas variantes incluem as decisões da H.14. A comparação que isola o acréscimo da H.18 é a de 352 contra 353, uma diferença de −0,19 ponto percentual. Os seis testes primários de McNemar bilateral exato contra H.14 tiveram p ajustado por Holm igual a 1. Com apenas uma discordância, os dados não permitem estabelecer equivalência. Os outros contrastes são descritivos. Há 169 contrastes por conjunto e 22 séries comuns aos seis conjuntos, incluindo o rascunho histórico H.2r.

Foram 494 execuções, 14 recusas indevidas e seis falhas nas 514 respondíveis. O CM-DAVINT médio foi 36,84% contra 36,85% da H.14. EX e CM não comprovam equivalência semântica. Nas 86 irrespondíveis, houve 68 recusas corretas e 18 tentativas, sem mudança. Foram 16/20 no MIMIC-IV e 26/33 em cada um dos outros dois esquemas clínicos. No SIHRD9 houve 69 resultados exatos e um aceito com colunas extras. O recorte das 11 falhas iniciais da série F manteve quatro acertos.

## Cobertura e custo

| Conjunto | Perguntas sondadas | Sem repetição detectada | Inconclusivas | Com repetição | Revisadas | Alteradas |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 11 | 1 | 9 | 1 | 1 | 1 |
| Spider | 17 | 8 | 0 | 9 | 0 | 0 |
| BIRD | 22 | 10 | 1 | 11 | 5 | 0 |
| MIMIC-IV | 16 | 6 | 0 | 10 | 8 | 0 |
| eICU | 16 | 10 | 0 | 6 | 5 | 0 |
| MIMIC-III | 12 | 6 | 0 | 6 | 6 | 0 |
| **Total** | **94** | **41** | **10** | **43** | **25** | **1** |

Das 600 entradas, 82 já eram abstenções, uma falhou na análise sintática e 423 ficaram sem bloco elegível. Houve 98 sondagens em 94 perguntas, com 47 sinais positivos em 43 perguntas. Em 18 das 43 faltava uma edição elegível. O tempo mediano de análise local nas 94 perguntas foi 0,063 s, com percentil 95 de 2,009 s. Das dez inconclusivas, nove consumiram aproximadamente dois segundos. O registro agrupa falhas de execução e de tempo. A cobertura no SIHRD9 foi especialmente limitada.

O Luna manteve 24 consultas das 25 revisadas. A mediana da revisão foi 2,62 s e o percentil 95 foi 4,81 s. As 25 chamadas adicionais custaram cerca de US$ 0,00934 pelos tokens e tarifas históricas. Somando o custo histórico da H.14 de US$ 0,37605, a estimativa do fluxo completo é US$ 0,38539. A estimativa exclui processamento local e preparo de catálogo. Os custos comparáveis de H.15, H.16 e H.17 foram aproximadamente US$ 0,5514, US$ 0,4627 e US$ 0,4127.

## Diagnóstico posterior à medição

A única regressão ocorreu em uma contagem de eventos filtrada por uma categoria. Cada evento correspondia à mesma linha da tabela de categorias. A troca por EXISTS passou a contar as categorias com pelo menos um evento. O sinal de repetição estava correto, mas se referia ao lado errado para a unidade solicitada.

Das 25 revisões, 16 eram acertos da H.14, oito eram erros em respondíveis e uma era uma tentativa em irrespondível. O [diagnóstico local](../../research/h18_diagnosis.py) executou todas as nove alternativas oferecidas nos oito erros. Todas executaram e nenhuma coincidiu com a referência. Portanto, mesmo uma seleção perfeita entre essas opções não recuperaria acertos na amostra. Essa análise usa as referências somente após a coleta e não altera resultados do agente.

Para uma próxima hipótese, vale identificar explicitamente qual entidade a pergunta mede e verificar se a junção multiplica essa entidade. Uma validação útil precisa ainda gerar uma alternativa que preserve a unidade pedida. A amostra reutilizada, a correlação entre perguntas e a cobertura parcial impedem generalizar o resultado para bancos inéditos.

## Conferência e reprodução

`python3 -S -m research.h18_tables` recompõe as tabelas principais a partir dos pares e confere os hashes com a biblioteca padrão. Essa conferência não executa consultas. O diagnóstico posterior tem comando separado para a rodada original completa.

Para uma nova rodada, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os artefatos privados de D.1, F.6, H.10 e H.14. O comando `prepare` audita, confere os artefatos e faz sondagens locais. Somente `generate` chama a API. A pergunta, o esquema, o SQL da H.14, o dialeto, os aliases com repetição e a descrição das alternativas podem sair do computador. As sondagens não enviam linhas, contagens ou ordinais. Use dados autorizados e armazenamento privado. Os filtros não asseguram anonimização.
```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h18-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --h14 "$PWD/runs/h14-luna-20261221" --out "$out")
python -m research.h18 prepare "${args[@]}"
python -m research.h18 generate "${args[@]}"
python -m research.h18 score "${args[@]}"
python -m research.h18_tables --export "$out"
```

Retome com as mesmas opções e pasta. As decisões e sondagens são salvas por pergunta. No lote original, após a exportação e conferência dos pares, usamos `python -m research.h18_diagnosis "${args[@]}"`. O diagnóstico exige os pares originais e grava o resumo em `$out/diagnosis/diagnosis.csv`. Nas repetições, latências, limites de execução e respostas do modelo podem variar.
