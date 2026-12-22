# H.14 | Descoberta automática de relações entre colunas

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Ativação](routes.csv) · [Relações](relations.csv) · [Decisões](decisions.csv) · [Conflitos](issues.csv) · [Consumo](usage.csv) · [Hashes](receipts.json)

A H.14 obteve **353/514 em EX (68,68%)**, dois ganhos e nenhuma perda frente à [H.13](../2026-12-21-h13/README.md). As duas correções vieram do SIHRD9 e usaram alternativas que a H.13 já conhecia. Nos três esquemas EHRSQL, a nova seleção acrescentou 21 revisões e manteve todas as respostas. Esta rodada de desenvolvimento não estabelece ganho de transferência.

## Intervenção

O [descobridor](../../healthbench/linking/relations.py) lê um recorte local por tabela sem receber perguntas. O cache privado depende da versão, do catálogo, do escopo e da fotografia do banco. A análise de 34 bancos encontrou 626 relações candidatas. Foram 410 dependências funcionais observadas, 25 ordens temporais, 95 vínculos apoiados por chave estrangeira, 61 vínculos candidatos por nome e sobreposição e 35 possíveis campos de descrição. Os grafos privados registraram 403 relações baseadas em prefixos e 223 em tabelas completas. A ordem física pode enviesar o recorte de até 2.048 linhas. Nulos e valores longos são excluídos. Relações em amostras podem falhar em outros registros.

A [H.14](../../healthbench/h14.py) mantém a seleção da H.13 e recupera relações incidentes às alternativas. Se a H.13 não encontrar concorrentes em uma pergunta temporal, a H.14 também procura pares de datas ordenadas na tabela do predicado. Exige pelo menos dez pares estritos na mesma direção e nenhuma inversão observada. A revisão pode trocar um identificador com citação válida da pergunta ou de uma definição autorizada. Um padrão observado ou uma descrição inferida isolada não autorizam a mudança. Projeção, junções e demais proteções estruturais da H.13 continuam em vigor. Os vínculos entre tabelas servem de contexto e não geram novas junções.

H.13 e H.14 partiram dos mesmos 600 rascunhos e catálogos da H.10. Verificamos a seleção, os bancos e as entradas da H.13 antes das chamadas. A H.14 fez uma revisão nova com GPT-6 Luna nos casos ativos, sem acesso às decisões anteriores ou ao avaliador. Reaplicamos a validação de grafia e a pontuação aos 600 itens, com os mesmos avaliadores SQLite e o adaptador DuckDB do SIHRD9.

## Comparação pareada

Cada conjunto tem 100 perguntas. O denominador de EX inclui todas as respondíveis, inclusive falhas e recusas indevidas. Ganhos e perdas indicam mudança de acerto frente à H.13.

| Conjunto | H.10 | H.12 | H.13 | H.14 | EX H.14 | Ganhos / perdas | Revisões H.13 → H.14 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 64 | 70 | 69 | 71/100 | 71,00% | 2 / 0 | 41 → 41 |
| Spider | 80 | 80 | 80 | 80/100 | 80,00% | 0 / 0 | 7 → 7 |
| BIRD Mini-Dev | 54 | 53 | 54 | 54/100 | 54,00% | 0 / 0 | 49 → 49 |
| EHRSQL 2024 · MIMIC-IV | 64 | 64 | 64 | 64/80 | 80,00% | 0 / 0 | 4 → 15 |
| EHRSQL · eICU | 42 | 42 | 42 | 42/67 | 62,69% | 0 / 0 | 0 → 6 |
| EHRSQL · MIMIC-III | 42 | 42 | 42 | 42/67 | 62,69% | 0 / 0 | 8 → 12 |
| **Total** | **346** | **351** | **351** | **353/514** | **68,68%** | **2 / 0** | **109 → 130** |

O ganho de 0,39 ponto percentual sobre a H.13 é descritivo. O teste bilateral exato de McNemar deu p = 0,50 no SIHRD9 e p = 1 nos demais conjuntos. Após Holm, todos os seis valores foram 1. Poucos pares discordantes, famílias relacionadas, reutilização da amostra e uma única rodada de revisão limitam a interpretação. O contexto e a seleção mudaram juntos. A variação do Luna também pode afetar a escolha.

H.13 e H.14 tiveram 494 execuções nas respondíveis, 14 recusas indevidas, seis falhas e CM-DAVINT médio de 36,85%. Ambas recusaram corretamente 68 das 86 irrespondíveis e tentaram responder 18. EX mede concordância com o resultado de referência no banco avaliado. A troca de coluna pode manter EX e alterar o significado da consulta.

## O que mudou

- **Cobertura.** Das 130 revisões, 110 receberam alguma relação entre colunas, 18 receberam somente padrões de repetição e duas repetiram o pedido da H.13 sem perfil. Em [relações](relations.csv), cada pergunta pode contar em vários tipos. A linha `fields` conta campos com informação de repetição. As ocorrências contam usos nas revisões e podem repetir a mesma relação. As outras 470 perguntas incluíam 82 abstenções, uma consulta não analisável e 387 rascunhos sem alternativa.
- **Decisões.** O Luna manteve 118 respostas e propôs 12 trocas. A validação de vínculo bloqueou uma. As 11 trocas aceitas usaram definições documentadas no SIHRD9, com sete erros corrigidos, dois erros mantidos e dois acertos mantidos frente à H.10. A conferência estrutural preservou as projeções. Nenhuma das 72 revisões por correspondência lexical mudou o SQL.
- **SIHRD9.** Frente à H.13, três consultas passaram a filtrar pela data de saída em lugar da internação. Duas passaram de erro a acerto exato e a terceira permaneceu exata. A H.14 teve 70 resultados exatos e um aceito com colunas extras. Acertou quatro das 11 falhas iniciais da série F, contra duas da H.13. No recorte separado de seis casos de data de competência acompanhados desde H.7, ambas acertaram cinco.
- **Transferência.** A ordem temporal acrescentou 11 revisões em MIMIC-IV, seis em eICU e quatro em MIMIC-III. Dessas 21, 18 já acertavam e três continuaram erradas. Os três conjuntos mantiveram 148 acertos em 214 respondíveis. As relações observadas não estabelecem por si sós qual evento deve definir um período de negócio.

## Outros controles e custo

Os [145 contrastes](contrasts.csv) abrangem todos os controles disponíveis por conjunto. Frente à H.12, a H.14 ganhou uma pergunta no SIHRD9 e uma no BIRD, sem perdas. Frente à H.11, teve 21 ganhos e cinco perdas em EX, mas perdeu seis recusas corretas. Frente à D.1, ganhou 49, perdeu 23 e passou de 67 a 68 recusas corretas. No SIHRD9 isolado, a H.2 continua à frente com 87 acertos. A H.14 ganhou uma pergunta e perdeu 17 frente a esse controle. São comparações exploratórias.

As 130 revisões consumiram US$ 0,0492 pelas tarifas históricas e tokens registrados, contra US$ 0,0357 da H.13 (+37,9%). A mediana foi 1,54 s por revisão e o percentil 95 foi 3,11 s. Somando em cada estratégia os US$ 0,3269 históricos da geração H.10, os totais estimados são US$ 0,3760 para H.14 e US$ 0,3625 para H.13 (+3,7%). O rascunho foi reutilizado. A estimativa exclui preparação do catálogo e processamento local.

Antes de adotar a H.14 como padrão, vale repetir as revisões nas mesmas alternativas com e sem o perfil, em bancos e perguntas ainda não usados no desenvolvimento. Isso separaria a contribuição do contexto da ampliação do seletor e permitiria estimar a variação entre chamadas.

## Conferência e reprodução

O verificador `python3 -S -m research.h14_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6, H.10 e H.13. Somente `generate` usa a API paga neste fluxo com os rascunhos congelados. São enviados a pergunta, o esquema, o SQL inicial dos casos ativos, o dialeto, o relógio e os candidatos quando disponíveis, além das alternativas e entradas recuperadas com seus tipos de evidência e o perfil relacional selecionado. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h14-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h10 "$PWD/runs/h10-luna-20261221" --h13 "$PWD/runs/h13-luna-20261221" --out "$out")
python -m research.h14 prepare "${args[@]}"
python -m research.h14 generate "${args[@]}"
python -m research.h14 score "${args[@]}"
python -m research.h14_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.
