# H.9 | Sondagens antes de gerar o SQL

[Protocolo](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Cobertura](coverage.csv) · [Sondas](probes.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

**H.9 recuperou 20 respostas e perdeu 16 frente a D.1.** O saldo de quatro acertos em 514 respondíveis coexistiu com duas recusas corretas a menos em 86 irrespondíveis. Nenhum dos seis contrastes primários atingiu 5% de significância após o ajuste de Holm. O custo adicional e as incertezas sobre o efeito da intervenção favorecem manter D.1 como referência geral.

## O que foi testado

A primeira chamada do GPT-6 Luna seleciona verificações a partir da pergunta, do esquema e do dialeto. O agente compara os nomes com o catálogo físico autorizado e executa consultas locais parametrizadas por identificadores validados, usando apenas modelos fixos de agregação. A segunda chamada gera o SQL com as instruções de C.3, candidatos de D.1 e eventuais observações qualitativas. A grafia é validada localmente como em D.1. O estudo não usa dicionário externo nem descrições inferidas por H.8.

O controle D.1 é histórico. A intervenção inclui a seleção das sondas pelo Luna, as consultas locais, a apresentação dos achados e o custo da chamada inicial. Apenas a segunda chamada repete a solicitação de D.1 quando não há achados. O efeito de cada mecanismo individual permanece em aberto. H.3 verificava as junções do SQL já gerado, com revisão condicional.

## Comparação nas seis amostras

São as [mesmas 100 perguntas por conjunto](../2026-12-21-samples/README.md). EX é a fração das respondíveis aceita pelo avaliador local. Falhas e abstenções indevidas permanecem no denominador. O SIHRD9 usa o adaptador DuckDB com séries locais. Os 55 aceites de H.9 nesse conjunto foram exatos.

| Conjunto | Respondíveis | D.1 | H.9 | Ganhos / perdas | Δ EX (p.p.) | Recusas corretas D.1 → H.9 |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 51 | 55 | 6 / 2 | +4,00 | — |
| Spider | 100 | 79 | 77 | 0 / 2 | −2,00 | — |
| BIRD Mini-Dev | 100 | 55 | 53 | 4 / 6 | −2,00 | — |
| MIMIC-IV | 80 | 63 | 62 | 2 / 3 | −1,25 | 16 → 16 de 20 |
| eICU | 67 | 40 | 44 | 6 / 2 | +5,97 | 26 → 25 de 33 |
| MIMIC-III | 67 | 39 | 40 | 2 / 1 | +1,49 | 25 → 24 de 33 |

Os totais são descritivos, pois os critérios de concordância diferem. D.1 e H.9 tiveram, respectivamente, 327 e 331 acertos, dez e nove abstenções indevidas, oito e quatro falhas nas respondíveis e CM-DAVINT médio de 36,91% e 36,92%. Das 16 regressões, todas trocaram um acerto por um resultado divergente. Nas irrespondíveis houve quatro ganhos e seis perdas de recusa, com 19 tentativas de D.1 e 21 de H.9. Os seis testes exatos bilaterais de McNemar tiveram p ajustado igual a 1. Isso não estabelece equivalência. Há dependência por família de perguntas e uma resposta por etapa e caso.

Nos cinco conjuntos SQLite, ambos acertaram 276 de 414, com 14 ganhos e 14 perdas. Nos três EHRSQL, H.9 acertou 146 de 214 contra 142 de D.1, com dez ganhos e seis perdas. H.5 e H.6 acertaram 145, com 69 e 71 recusas corretas, contra 65 de H.9. No SIHRD9, H.9 ficou abaixo das configurações documentadas F.6 (80), H.2 (87) e H.7 (72). Não recuperou nenhuma das 11 falhas selecionadas antes de H.1. A concordância com uma referência em uma instância não demonstra equivalência semântica ou validade assistencial.

### Contrastes secundários nas 514 respondíveis

| Controle | Acertos do controle | Ganhos de H.9 | Perdas de H.9 |
|---|---:|---:|---:|
| F.3 | 276 | 81 | 26 |
| H.1 | 290 | 88 | 47 |
| H.2 | 297 | 85 | 51 |
| H.3 | 294 | 85 | 48 |
| H.4 | 332 | 23 | 24 |
| H.5 | 325 | 22 | 16 |
| H.6 | 325 | 22 | 16 |
| H.7 | 343 | 25 | 37 |
| H.8 | 327 | 21 | 17 |

As [115 comparações](contrasts.csv) incluem todas as condições históricas disponíveis na matriz do Luna, inclusive repetições. H.7 repetiu D.1 nos três EHRSQL. G.1 só foi medida com Qwen e fica fora desta matriz.

## Alcance das verificações

Das 702 propostas, 655 produziram sinais, 40 ficaram abaixo do suporte mínimo, sete foram rejeitadas antes da execução e nenhuma falhou durante a execução. Foram 430 observações de junção, 114 de granularidade, 82 de dependência e 29 de ordem entre campos. A inspeção considera prefixos limitados e chaves individuais, sem filtros da consulta final. Pode haver chaves compostas, colações, datas textuais e relações fora da amostra. Não deduzir a convenção de competência pela ordem entre datas.

Houve ao menos uma observação em 328 de 600 perguntas. Nas 287 respondíveis desse grupo, H.9 acertou 165 e D.1 acertou 161, com 15 ganhos e 11 perdas. Nas outras 227 respondíveis, a repetição da solicitação de D.1 produziu cinco ganhos e cinco perdas. No eICU, o saldo foi +1 com observações e +3 sem observações. Os grupos foram selecionados pelo modelo, com dificuldades potencialmente distintas. Para estimar o efeito do contexto, o próximo controle deveria repetir a geração com os mesmos planos e ocultar aleatoriamente as observações em uma condição pareada.

## Consumo e latência

Foram 600 planos e 600 gerações finais distintos. Pelas tarifas históricas, a seleção custou US$ 0,2275 e a geração final US$ 0,3095, total estimado de US$ 0,5371. A soma dos tempos das duas chamadas e da sondagem por pergunta teve mediana de 7,85 s e percentil 95 de 16,33 s. Esses tempos excluem fila, abertura de conexão, leitura do catálogo, execução da resposta e avaliação. Custos locais não estão incluídos.

## Conferência e reprodução

O verificador `python3 -S -m research.h9_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6 e H.7–H.8. Use a raiz do projeto e uma pasta privada inédita. Somente `plan` e `generate` usam a API paga. A primeira etapa envia pergunta, esquema e dialeto. A segunda inclui o contexto original de D.1, com relógio e candidatos quando disponíveis, e as observações qualitativas. Os filtros não garantem anonimização.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h9-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h78 "$PWD/runs/h78-luna-20261221" --out "$out")
python -m research.h9 prepare "${args[@]}"
python -m research.h9 plan "${args[@]}"
python -m research.h9 probe "${args[@]}"
python -m research.h9 generate "${args[@]}"
python -m research.h9 score "${args[@]}"
python -m research.h9_tables --export "$out"
```

Na coleta original, `score --follow` acompanhou a geração em outro processo após o término de `probe`. Retome cada fase com a mesma pasta. Os resultados derivados ficam em `$out/results/`. Perguntas, planos, observações por campo e consultas geradas permanecem privados.

### Registro de execução

Antes da primeira sonda, a verificação de integridade comparou o hash do pedido de planejamento ao da entrada completa de D.1 e interrompeu a execução. A correção em `research/h9.py` passou a validar o pedido de planejamento com a mesma serialização de `raw_job` usada na coleta. A versão inicial tinha SHA-256 `c38f219c16453245a9ed01530497c57790415126f939c1cfbad245316ea2bd36` e a corrigida `428167978f77994db37915514583889fd8d0879d253888886dfcda1a1ee75b6b`. Preservamos o manifesto inicial. Uma nova preparação confirmou a igualdade dos hashes restantes, dos bancos, das 600 entradas e da seleção. Revalidamos cada plano e seu hash antes de retomá-lo. Nenhuma chamada foi repetida e as instruções, os critérios de inclusão e a pontuação permaneceram iguais.
