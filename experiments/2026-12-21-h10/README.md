# H.10 | Catálogo semântico persistente sobre D.1

[Protocolo anterior à coleta](protocol.md) · [Métricas](metrics.csv) · [Contrastes](contrasts.csv) · [Pares](paired.csv) · [Cobertura](coverage.csv) · [Fontes](sources.csv) · [Consumo](usage.csv) · [Recibos](receipts.json)

**H.10 acertou 346 das 514 perguntas respondíveis (67,32%).** A D.1 histórica acertou 327 (63,62%). Houve 42 ganhos e 23 perdas. Treze dos 19 acertos líquidos vieram do SIHRD9, onde havia documentação externa. A H.7 superou a H.10 nesse conjunto por oito acertos. O saldo agregado de três acertos a favor da H.10 sobre a H.7 é pequeno diante dos 53 pares discordantes.

## O que mudou no agente

O [catálogo](../../healthbench/linking/semantic_catalog.py) aceita um banco autorizado e uma versão das fontes. Cada entrada pode guardar o tipo declarado, observações qualitativas do perfil E.1, uma definição documental e uma hipótese de H.8. A versão do formato, o hash do banco, as tabelas e colunas autorizadas, a versão da indução, o modelo e o hash da documentação identificam o arquivo privado. O agente confere sua integridade antes de reutilizá-lo. Um hash detecta mudanças acidentais. O diretório precisa ser confiável.

O [agente H.10](../../healthbench/h10.py) busca até 12 entradas relevantes pelo mesmo índice lexical de H.7, com prioridade para campos temporais em perguntas de tempo. Para cada campo usa a confirmação da sessão se fornecida, depois a definição documentada e, por último, a hipótese. Confirmações ficam em memória e nenhuma foi usada nesta avaliação. O agente identifica a origem de cada significado e distingue prefixos observados de dados completos. Um padrão no banco pode sugerir granularidade, mas não estabelece uma regra institucional.

A geração preserva as instruções de C.3, os candidatos, a validação local de grafia de D.1 e o adaptador DuckDB do SIHRD9. O identificador do catálogo fica no recibo local da entrada. Sem definição recuperada, o pedido ao modelo repete o contexto de D.1. O mecanismo não aprende com o resultado do avaliador.

## Resultados pareados com GPT-6 Luna

Amostras de 100 perguntas por conjunto. EX inclui as abstenções indevidas e as falhas no denominador das respondíveis. As colunas de ganhos e perdas comparam H.10 a D.1. CM-DAVINT mede a sobreposição dos componentes SQL. Recusas corretas referem-se apenas às irrespondíveis.

| Conjunto | D.1 | H.10 | Ganhos / perdas | EX H.10 | CM H.10 | Recusas D.1 → H.10 |
|---|---:|---:|---:|---:|---:|---:|
| SIHRD9 | 51/100 | 64/100 | 15 / 2 | 64,00% | 40,88% | — |
| Spider | 79/100 | 80/100 | 2 / 1 | 80,00% | 41,58% | — |
| BIRD Mini-Dev | 55/100 | 54/100 | 6 / 7 | 54,00% | 36,67% | — |
| EHRSQL 2024 · MIMIC-IV | 63/80 | 64/80 | 6 / 5 | 80,00% | 40,31% | 16 → 16 de 20 |
| EHRSQL · eICU | 40/67 | 42/67 | 6 / 4 | 62,69% | 30,58% | 26 → 26 de 33 |
| EHRSQL · MIMIC-III | 39/67 | 42/67 | 7 / 4 | 62,69% | 26,21% | 25 → 26 de 33 |

Apenas SIHRD9 atingiu 5% nos seis testes primários de McNemar bilateral exato com Holm (p ajustado de 0,0141, demais iguais a 1). Foram 63 resultados exatos e um aceito com colunas extras. No mesmo conjunto, H.2 teve 87 aceitos e 76 exatos, H.3 teve 86 e 78, F.6 teve 80 e 72, H.7 teve 72 e 71. Das 11 falhas iniciais do SIHRD9 acompanhadas desde a série F, H.10 recuperou uma.

Nas três bases EHRSQL sem dicionário externo, H.10 passou de 142 para 148 acertos em 214 respondíveis frente à D.1 (19 ganhos e 13 perdas). No conjunto das 514, as abstenções indevidas subiram de 10 para 14, as falhas caíram de oito para seis e o CM médio passou de 36,91% para 36,85%. Das 86 irrespondíveis, H.10 recusou 68 e tentou 18. Foram três recusas recuperadas e duas perdidas.

### Comparações exploratórias

Cada linha resume um controle histórico com cobertura nos seis conjuntos. Ganhos e perdas são da H.10 nas 514 respondíveis. Os [121 contrastes por conjunto](contrasts.csv) também incluem controles de cobertura parcial. F.6, por exemplo, só está disponível no SIHRD9 neste protocolo.

| Controle | Acertos | Ganhos / perdas da H.10 | Recusas corretas do controle |
|---|---:|---:|---:|
| C.3 | 313 | 52 / 19 | 68 |
| D.1 | 327 | 42 / 23 | 67 |
| F.3 | 276 | 94 / 24 | 71 |
| H.1 | 290 | 92 / 36 | 71 |
| H.2 | 297 | 90 / 41 | 73 |
| H.2r | 293 | 89 / 36 | 71 |
| H.3 | 294 | 89 / 37 | 71 |
| H.4 | 332 | 41 / 27 | 65 |
| H.5 | 325 | 39 / 18 | 69 |
| H.6 | 325 | 40 / 19 | 71 |
| H.7 | 343 | 28 / 25 | 69 |
| H.8 | 327 | 38 / 19 | 64 |
| H.9 | 331 | 36 / 21 | 65 |

### Onde a recuperação falhou

No SIHRD9, H.10 ganhou duas e perdeu dez frente a H.7. Revisitamos após a coleta os seis ganhos de H.7 sobre D.1 associados à escolha entre data de entrada e de saída na [análise anterior](../2026-12-21-h78/README.md). Em quatro, a H.10 recuperou a definição documental que identifica a data de competência. Só uma dessas quatro consultas usou a saída e acertou. Nas outras três o SQL usou a entrada. Nas duas restantes a definição da saída ficou fora das entradas recuperadas e o SQL também usou a entrada. O recorte foi selecionado pelos acertos da H.7. Serve para distinguir falha de recuperação de falha de aplicação, sem estimar a frequência geral desses erros.

### Cobertura, custos e limites

Reabrimos os 34 catálogos em disco. A busca retornou entradas em 581 perguntas. Em 297 houve alguma definição documental, contando os rótulos de Spider, as descrições de BIRD e o dicionário SIHRD9. Entradas documentadas e inferidas podem aparecer juntas para campos diferentes. Nas 19 repetições do contexto D.1 havia oito respondíveis, com os mesmos cinco acertos.

As 600 novas chamadas custaram cerca de US$ 0,3269 pelas tarifas históricas e tokens registrados. A latência de geração teve mediana de 3,98 s e percentil 95 de 11,54 s. Reaproveitamos as 59 chamadas de indução da H.8 (US$ 0,0372 históricos). Esses números excluem execução local e trabalho de documentação. O estudo não mediu a economia de tempo entre construção e reutilização.

Uma geração por pergunta com controles históricos não isola variação entre rodadas. Os itens são de desenvolvimento, reutilizados, com famílias dependentes. A combinação de fontes, a seleção das entradas e as instruções mudaram juntas. Não se pode atribuir o ganho à persistência ou à proveniência isoladamente. EX não comprova equivalência semântica. Mantemos D.1 como referência e H.10 como candidata para replicação independente.

## Conferência e reprodução

O verificador `python3 -S -m research.h10_tables` usa somente a biblioteca padrão e os arquivos públicos. Ele recompõe as métricas e os contrastes a partir dos pares e confere os hashes. Não executa SQL. A coluna `draft` indica o rascunho H.2r da rodada de H.3. A coluna `c3r` corresponde à repetição de C.3 no desenvolvimento.

Para repetir com novas chamadas, siga o ambiente de [H.7–H.8](../2026-12-21-h78/README.md). São necessários os bancos autorizados e os manifestos privados de D.1, F.6, H.7–H.8 e H.9. Somente `generate` usa a API paga neste fluxo com a indução congelada. São enviados a pergunta, o esquema, o relógio e os candidatos quando disponíveis, além das entradas recuperadas com seus tipos de evidência. Os filtros não garantem anonimização. Use dados e documentação autorizados. Guarde os catálogos em diretório privado.

```bash
set -e
umask 077
source .venv/bin/activate
out=$(mktemp -d "$PWD/runs/h10-XXXXXXXX")
base="$PWD/runs/sih-luna-Unl7NQXX"
src="$PWD/../../text-to-sql-chatbot"
export PYTHONPATH="$base/deps:$PWD"
args=(--source "$src" --db "$PWD/../../databases/sihrd9.duckdb" --base "$base" --prior "$PWD/runs/f456-luna-fJuFN4fm" --h78 "$PWD/runs/h78-luna-20261221" --h9 "$PWD/runs/h9-luna-20261221" --out "$out")
python -m research.h10 prepare "${args[@]}"
python -m research.h10 generate "${args[@]}"
python -m research.h10 score "${args[@]}"
python -m research.h10_tables --export "$out"
```

Na coleta, `score --follow` acompanhou a geração em outro processo. Retome com as mesmas opções e o mesmo diretório. A exportação confere os hashes privados e gera os derivados em `$out/results/`. Apenas os derivados sem conteúdo clínico são públicos.
