# Modelos abertos nas seis amostras de desenvolvimento

Protocolo HF v1, preparado sobre a base `88127cf` antes da geração remota com perguntas reais. A hipótese é que o efeito das evidências e do planejamento sobre D.1 varie entre modelos e entre esquemas. As [600 perguntas fixas](../2026-12-21-samples/README.md) incluem 514 respondíveis e 86 irrespondíveis. A seleção é de desenvolvimento. O prefixo de 50 perguntas do SIHRD9 faz parte desta amostra. As rodadas anteriores do Ollama e do Luna permanecem separadas.

## Matriz proposta e verificação local

O primeiro modelo proposto é [Qwen2.5-Coder-14B-Instruct](https://huggingface.co/Qwen/Qwen2.5-Coder-14B-Instruct/tree/aedcc2d42b622764e023cf882b6652e646b95671). A tabela registra a contagem local de entradas preparadas com o tokenizador dessa revisão. Nenhuma célula representa acurácia.

| Conjunto | Perguntas | Respondíveis | Chamadas planejadas | Tokens de entrada | Maior prompt |
|---|---:|---:|---:|---:|---:|
| SIHRD9 | 100 | 100 | 1.200 | 5.300.710 | 6.340 |
| Spider | 100 | 100 | 1.100 | 1.524.035 | 3.322 |
| BIRD Mini-Dev | 100 | 100 | 1.100 | 3.044.310 | 9.319 |
| EHRSQL 2024 MIMIC-IV | 100 | 80 | 1.100 | 4.612.937 | 6.318 |
| eICU | 100 | 67 | 1.100 | 3.109.378 | 4.199 |
| MIMIC-III | 100 | 67 | 1.100 | 4.932.823 | 6.858 |
| Total | 600 | 514 | 6.700 | 22.524.193 | 9.319 |

A matriz `d1-ef` gera C.3 e deriva D.1 da mesma resposta por validação de grafia. Com E.1–E.5 e F.1–F.5, são 11 chamadas por pergunta em todos os conjuntos. Apenas o SIHRD9 tem definições aprovadas para F.6. Não se imputa zero aos conjuntos sem dicionário. G.1 exige outra política de chamadas e fica fora desta matriz. Para estudos separados, `ef` omite o controle (6.100 chamadas) e `all` acrescenta A, B, B.1, B.2, C.1 e C.2 à matriz principal (10.300 chamadas). Cada desenho usa uma pasta inédita.

No SIHRD9, o adaptador confere referências, banco, catálogo e contextos dos estudos anteriores e usa DuckDB. Nos demais conjuntos, preserva as referências e os construtores de [amostras SQLite](../../research/sample_local.py). Em SQLite, E e F usam perfis sem tabelas declaradas públicas. C.3 usa o vinculador original. As posições são intercaladas entre os conjuntos e as variantes em cada posição são permutadas com a semente 20261221. Uma interrupção pode deixar condições com tamanhos diferentes.

## Configuração e custo

Uma NVIDIA L40S de 48 GB, vLLM 0.11.2, BF16, temperatura zero, semente 42, sem cache de prefixo, até oito sequências e 1.536 tokens de saída. A janela de 12.288 evita perder texto em 21 entradas do BIRD e 100 do MIMIC-III que excederiam a reserva de saída na janela de 8.192. O adaptador interrompe diante de uma divergência de tokenização. O modelo em BF16 difere do Ollama Q4_K_M. A comparação entre provedores não isola quantização.

O piloto de velocidade usou 44 entradas sintéticas sem JSON obrigatório e janela de 8.192. Foram 204.100 tokens de entrada, 6.545 de saída e 79,11 s de geração. Extrapolar a mesma taxa de 33,37 chamadas por minuto e reservar 208 s de custo fixo dá cerca de 205 minutos arredondados e US$ 6,19, incluindo a porta privada. A [tabela de preços](https://huggingface.co/docs/hub/jobs-pricing) indicava US$ 1,80/h pela GPU e US$ 0,01/h pela porta. O custo efetivo depende da distribuição dos comprimentos, JSON, rede e reinicializações. O piloto não mediu qualidade. O tempo de avaliação local é adicional.

## Como reproduzir

Use o ambiente de D.1, o avaliador do SIHRD9 e os [contextos históricos privados](../2026-12-21-qwen-ef/README.md). O tokenizador é baixado antes do preparo. Cada modelo deve usar os arquivos da sua revisão e uma pasta nova se o tokenizador mudar. Confira os [hashes](preflight.json) antes da geração. O verificador compara a amostra com os manifestos congelados. Nenhuma etapa de preparação provisiona GPU.

```bash
set -e
umask 077
source .venv/bin/activate
root=$(mktemp -d "$PWD/runs/hf-samples-XXXXXXXX")
src="$(cd ../../text-to-sql-chatbot && pwd)"
db="$PWD/../../databases/sihrd9.duckdb"
base="$PWD/runs/sih-luna-Unl7NQXX"
model=Qwen/Qwen2.5-Coder-14B-Instruct
revision=aedcc2d42b622764e023cf882b6652e646b95671
mkdir "$root/tokenizer"
for file in tokenizer.json tokenizer_config.json
do
  curl -fsSL "https://huggingface.co/$model/resolve/$revision/$file" -o "$root/tokenizer/$file"
done
python -m pip install --target "$root/hub" huggingface_hub==1.29.0
python -m pip install --no-deps --target "$root/deps" tokenizers==0.22.1 Jinja2==3.1.6 MarkupSafe==3.0.3 duckdb==1.5.5 PyYAML==6.0.3 sqlparse==0.6.1
export PYTHONPATH="$root/deps:$root/hub${PYTHONPATH:+:$PYTHONPATH}"
python -m healthbench.cm --prepare
python -m research.hf_samples --matrix d1-ef --out "$root" --source "$src" --db "$db" --base "$base" \
  --e "$PWD/runs/e-luna-ItSHUtAY" --f "$PWD/runs/f-luna-oc87ISeC" --f456 "$PWD/runs/f456-luna-fJuFN4fm"
python -m research.hf_matrix init --out "$root" --context 12288 --model "$model" --revision "$revision"
```

A geração abaixo contrata uma GPU e envia pergunta, esquema, relógio opcional e evidências da variante, que podem incluir valores e definições de domínio. Requer autorização para o serviço e para o uso desses dados. O cliente usa o [proxy autenticado do Jobs](https://huggingface.co/docs/hub/jobs-configuration) e desabilita o registro de requisições no vLLM. Os filtros não garantem anonimização. O arquivo do banco, as chaves de avaliação, os gabaritos e a pontuação permanecem no Mac. Não inclua credenciais na linha de comando. Autentique a conta com `hf auth login` e defina `HF_ACCOUNT` e `MAX_USD` com a conta e o limite autorizado para **uma** execução. Não há recarga ou relançamento automático.

```bash
python -m research.hf_job --out "$root" --model "$model" --revision "$revision" --context 12288 \
  --account "${HF_ACCOUNT:?}" --max-usd "${MAX_USD:?}" --allow-private-prompts
```

O orçamento limita a duração do Job, com reserva para arredondamento. Descontar custos anteriores antes de definir o limite da retomada. O processo confere a primeira resposta antes do paralelismo e salva cada resposta recebida em arquivo atômico. Truncamentos e respostas inválidas ficam registrados. Falhas de transporte deixam o item pendente. Ao encerrar, solicita o cancelamento da GPU. Confira o estado final do Job e o consumo na Hugging Face. Após uma interrupção, preserve a pasta, o ambiente, os parâmetros e os hashes e execute novamente somente as etapas necessárias.

```bash
python -m research.hf_matrix status --out "$root" --model "$model" --revision "$revision" --context 12288
python -m research.hf_matrix score --out "$root" --model "$model" --revision "$revision" --context 12288 \
  --source "$src" --base "$base" --db "$db"
```

## Como ler os resultados

Em `models/`, cada combinação de modelo, revisão e janela possui respostas, pontuações, recibos de Jobs, `progress.json` e `matrix.csv`. O arquivo `models/comparison.csv` reúne as condições que compartilham o manifesto de entrada. A matriz é atualizada a cada 25 respostas, no encerramento e a cada conjunto pontuado. O comando de estado lê os arquivos individuais. Repetir a pontuação processa somente resultados pendentes. O mesmo SQL inicial de C.3 aparece também em D.1, sem repetir os tokens de geração. Use o total de chamadas do JSON para evitar dupla contagem.

O relatório deixa métricas vazias até concluir a respectiva condição. EX usa todas as respondíveis, incluindo erros e abstenções indevidas. CM-DAVINT v1 também usa as respondíveis, com zero sem SQL. Nas irrespondíveis, separam-se recusas, tentativas e falhas de formato. Os ganhos e perdas são pareados com D.1 do mesmo modelo. A soma das latências individuais inclui chamadas concorrentes. Use a duração de cada Job para estimar custo. A aceitação pelo avaliador não comprova equivalência semântica. Os resultados de desenvolvimento não alteram o artigo congelado.
