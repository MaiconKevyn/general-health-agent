# Verificação adicional de %Y

Inspeção durante o processamento revelou 66 previsões com retorno ao SQL principal no teste de sensibilidade. O verificador conservador compara o texto completo em minúsculas com o pós-processado, que reintroduz %Y maiúsculo em formatos de ano. Isso pode impedir a restauração mesmo fora da expressão temporal. Os resultados primários e os da sensibilidade original são mantidos. A análise a seguir é posterior à inspeção de resultados parciais, sem ajuste do agente.

Avaliar os mesmos 66 casos sem tocar em %Y. Mascarar exclusivamente literais conferidos, reintroduzi-los em minúsculas e exigir igualdade byte a byte com a consulta principal. Restaurar só a caixa ASCII dos literais dentro das posições mascaradas. Em nenhuma hipótese alterar o relógio, o ano, uma outra parte do SQL, o rótulo ou a pergunta. Recalcular diferenças sobre a partição inteira, separadas da análise original. Sem chamadas ao modelo.
Sat Dec 19 23:00:28 UTC 2026
