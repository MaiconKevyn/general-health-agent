# Desenvolvimento contínuo do agente

A [matriz do artigo](../ablation/contrasts.csv) conserva os 17 contrastes registrados. Os protótipos a seguir usam a configuração de H.10 sem documentação e têm identificadores próprios. A [revisão da literatura](literatura.md) descreve os trabalhos originais. Dados, variantes e custos de um teste novo precisam de autorização própria.

## Seleção de esquema

[focus-v1](../healthbench/components/focus.py) retém campos recuperados, valores encontrados e termos da pergunta. Completa caminhos por chaves estrangeiras declaradas, inclusive chaves compostas. Se houver views, componentes desconexos, falta de sinal ou ausência de economia de bytes, envia o esquema completo. Em SQLite sintético conferimos os caminhos e o retorno ao esquema original. O efeito sobre EX e a omissão de campos em bases reais continuam em aberto. Comparar com H.10 e com o esquema inteiro no mesmo formato.

## Correção após execução

[repair](../healthbench/components/repair.py) faz até uma revisão de H.10 após erro SQL, resultado vazio ou todos os valores nulos. O modelo recebe a categoria do sinal e o SQL anterior. Um vazio pode ser correto. Conferir regressões e perda de restrições além de ganhos e recusas. A [triagem autorizada](decisoes.md) mede essa hipótese e a remoção dos valores. O [G.1](../healthbench/components/compiler.py) parte de C.3 com grafia de D.1 e só reage a erro de compilação.

## Confiança e abstenção

[confidence-v1](../healthbench/components/confidence.py) usa até duas gerações extras independentes para verificar a consulta inicial. Conta resultados idênticos na mesma ordem e, entre eles, estruturas SQL normalizadas iguais. Não troca a resposta pela mais frequente. O [voto da P9.1](protocolo.md#voto-congelado) escolhe entre saídas pré-existentes.

Em SQLite, use a interface Python com um cliente que faça sorteios independentes. O executor de lotes compartilha respostas idênticas e por isso exclui essa variante. Na calibração, reserve famílias de avaliação antes de gerar e use uma pasta de catálogo privada, separada da avaliação. O exemplo abaixo requer dados, modelo e orçamento autorizados.

```python
from evaluation.reliability import fit
from healthbench.adapters.sqlite import SQLite
from healthbench.agent import prepare
from healthbench.config import PRESETS

preset = PRESETS["confidence-v1"]
audit = prepare(SQLite(snapshot), preset, client, model, cache=private_calibration)
record = audit(question, audit=True)

# Apenas o avaliador conhece as famílias e o acerto do SQL inicial.
calibration = fit(records, evaluation_families=reserved, threshold=threshold)
ask = prepare(
    SQLite(snapshot),
    preset,
    client,
    model,
    cache=private_evaluation,
    calibration=calibration,
)
answer = ask(new_question)
```

Cada registro de ajuste contém família, `first_signal`, `agreement` e acerto booleano de `initial_sql`. O [avaliador](../evaluation/reliability.py) rejeita sobreposição das famílias informadas. Fixar tabela e limiar antes de avaliar. O limite inferior de Wilson de 95% deve atingir o limiar. Sem suporte, com vazio ou apenas nulos, há abstenção. Fora da auditoria, a ausência da tabela bloqueia a pergunta. Avaliar EX, cobertura, recusas, tentativas, custo e RS(10). Ainda não há calibração real ou ganho demonstrado.
