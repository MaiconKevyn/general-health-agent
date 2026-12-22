# Réplica da RQ3 com Mini

Proposta de continuação. A preparação conferiu os arquivos privados da primeira rodada e a correspondência dos 4.741 itens com o painel do Luna. Os dois comandos abaixo são locais. Nenhum deles faz chamadas ou lê uma chave de API. Uma réplica prospectiva exige outro estudo, com o protocolo completo registrado antes da coleta.

```bash
python3 -S -m research.audit_replication
.venv/bin/python -m research.audit_replication --check-local runs/mini-2026-12-20
```

## Preparação conferida

Reutilizar a rodada original somente se a revisão `gpt-5.4-mini-2026-03-17`, o contrato da API e a configuração de geração permanecerem disponíveis nas mesmas condições. Os [hashes de entrada](inputs.sha256) fixam o [manifesto Mini](../2026-12-20-mini/manifest.json), as respostas derivadas e o estudo de variabilidade. A conferência privada reconstrói as 6.275 respostas do manifesto original e seleciona apenas os três painéis clínicos na mesma ordem de Luna. A ordem de geração proposta usa índices iniciados em zero, embaralhados uma vez por rodada com Random(20261222 + rodada). Os hashes SHA-256 são do vetor de posições serializado como JSON compacto.

| Rodada proposta | Itens | SHA-256 da ordem |
|---|---:|---|
| R2 | 4.741 | `3a041e417d3e26dca48a34919be10d11e2a2e26e685fa21066b9f7e56e7cfc0f` |
| R3 | 4.741 | `ad992f6c6de513f8c1ad3c38f5b8e69a2f99bc3613e147d9eef2d9c06de07265` |

[Projeção](mini-plan.csv) para duas rodadas com o mesmo volume de tokens de R1. As tarifas históricas foram US$ 0,75 por milhão na entrada, US$ 0,075 com cache e US$ 4,50 na saída. Estimativa de US$ 8,58 com o mesmo aproveitamento de cache ou US$ 20,23 sem cache. Nenhum cenário é um teto nem uma cotação atual. Não inclui novas tentativas, alterações de consumo, trabalho humano ou infraestrutura. Conferir condições de processamento, preços, limites, modelo, autorização institucional e orçamento antes de qualquer envio.

## Desenho a congelar antes de gerar

1. Reservar destinos inéditos, registrar versões e hashes de prompts, modelo, ambiente, dados, relógios e avaliadores. Manter C.3, D.1 e o controle simples na mesma geração. Validar as referências e o alinhamento das posições. Fixar limite financeiro e de chamadas, concorrência, tratamento de falhas e regra de interrupção antes da primeira solicitação.
2. Coletar uma resposta por pergunta em cada rodada sem seleção pelo escore. Verificar completude, modelo e IDs de resposta distintos entre as três rodadas. Uma divergência de versão exige desenho novo. Preservar custos, latências e falhas. Não substituir perguntas.
3. Reproduzir o filtro estrito já especificado no [protocolo](protocol.md). O desfecho primário é a fração de divergências estritas de R1 entre respondíveis com três acertos de execução e igualdade integral em R1, separada por esquema e combinada por pergunta. Usar a mesma estratégia da [RQ3](../2026-12-20-rq3/protocol.md) com 10.000 reamostragens por família e esquema. Manter o denominador das perguntas com falha posterior separado. Sem denominador, registrar resultado indefinido.
4. Nos desfechos secundários, relatar a fração omitida, o contraste padronizado, a persistência entre controles completos e a intervenção em comum. Comparar modelos também nas interseções de elegibilidade, reamostrando a mesma família para ambos e preservando pares. Divulgar perdas, ganhos, limites de tempo, exclusões e exposição por cenário.
5. Informar EX e recusas corretas nos painéis completos, independentemente dos testes de intervenção. A réplica compartilha provedor, dados e referências. O teste de transferência para novos modelos ou novos bancos exige outro desenho.
