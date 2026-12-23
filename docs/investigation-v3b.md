# Investigation-v3 · Fase B de correção seletiva

**RQ4.** Uma correção mínima orientada por requisitos independentes recupera erros das duas candidatas sem perder acertos da v1? A proteção evita regressões que ocorreriam se a simples execução bastasse? A priorização com observações melhora o resultado sobre a priorização estrutural?

## Entradas e braços

Autenticar a H.21, as decisões da [v1](investigation-v1.md), os pedidos, as observações e as duas ordenações seladas da [fase A](investigation-v3a.md). Mesmas fotografias e posições. Não recalibrar riscos, cotas ou desempates. A v1 é a resposta mantida fora das filas e em caso de falha. Nos pares sem arbitragem prévia, a v1 já conserva H.14 sem documentação.

- Análise principal de saúde nas 400 posições, com 70 vagas por fila, incluindo irrespondíveis. Análise secundária nas 600 posições dos seis conjuntos, com 89 vagas por fila. Aplicar cada ordenação separadamente. Não somar as duas análises nem transferir correções entre filas.
- **Protegido.** Fila com observações e validação local da correção.
- **Estrutural.** Fila estrutural com a mesma validação e as mesmas propostas. Isola só o efeito da priorização. Depois do encaminhamento, os três braços têm acesso às mesmas evidências.
- **Permissivo.** Fila com observações. Aceitar toda proposta nova que execute em leitura nos limites do adaptador. Isola o efeito da proteção.

Reutilizar uma chamada de gpt-6-luna por pergunta na união das quatro filas. São 112 chamadas de até 3.072 tokens de saída, sem repetição de entrega incerta. Estimativa incremental de US$ 0,06 a 0,10, teto de US$ 0,15 com reserva para pedidos em trânsito. Enviar pergunta, dialeto, relógio aplicável, nomes declarados, SQL atual e alternativo, requisitos independentes, suspeitas e sinais categóricos locais. Perguntas e SQL podem conter valores. Sem envio de linhas, contagens, gabarito, notas, identidade de sistemas ou conjunto, posição, família e decisão de encaminhamento. Desativar armazenamento no pedido. Não incluir o resultado da v2, que usou contexto diferente.

## Autorização da troca

Luna pode manter a resposta ou redigir uma única consulta C. Exigir um único SELECT novo em relação às duas alternativas após normalização, com execução autorizada em leitura. Resultado vazio pode ser válido. Sem nova tentativa ou juiz pago. A proteção também exige trecho literal da pergunta, descrição de defeito, evidência, mudança, plano com suporte claro, campos válidos e efeito observado. A presença de uma citação não valida sua relevância.

Comparar a árvore normalizada com a resposta da v1. Permitir uma mudança localizada na expressão agregada, no denominador, na contagem distinta, na coluna de saída, no evento temporal, na chave de junção ou na condição de filtro. Uma condição nova preserva os predicados existentes, usa campo solicitado e literais citados. Para erro SQL confirmado, aceitar a troca de um identificador por outro ancorado no plano. Indisponibilidade ou tempo esgotado não comprovam erro de SQL.

Exigir redução do sinal pertinente à categoria e nenhuma piora dos sinais estruturais ou novos conflitos observados. Contagem distinta exige repetição observada. Mudança de chave exige multiplicidade observada. Para C reutilizar verificações idênticas da fase A ou examinar até 4.096 linhas sob os mesmos limites locais de cinco segundos. Falha na verificação necessária preserva a v1. Para consultas executáveis comparar os resultados com multiplicidade e respeitar ordenação explícita. Não presumir convenção institucional por frequência. Essas restrições são aproximações conservadoras, sem garantia de correção semântica.

## Pontuação e decisão

Selar todas as respostas antes de avaliar C. Registrar a autorização de cada proposta antes de acessar sua referência. Avaliar uma vez a consulta executável, compartilhar o resultado e reusar as notas históricas quando não houver troca. Uma falha na referência interrompe a avaliação. Manter todos os denominadores. Informar ganhos, perdas, recuperações de erros compartilhados, acertos protegidos, ganhos impedidos, falhas, recusas e custo por conjunto.

O desafio principal exige recuperar ao menos um erro compartilhado em saúde, não perder acertos, melhorar a média de EX com peso igual entre os quatro conjuntos e preservar as 68 recusas corretas. Relatar também qualquer regressão fora da saúde e verificar se a proteção reduz perdas frente ao permissivo. Comparar com o estrutural para avaliar a fila. Usar 10.000 reamostragens pareadas por famílias nos três EHR e por pergunta no SIHRD9. Triagem exploratória em dados já conhecidos, com uma geração por pergunta selecionada. Adoção exige a regra integral do projeto. Não há autorização para outra população.
