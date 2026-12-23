# Instruções do General Health Agent

When a user message starts with `/make-mr`, use the personal `make-mr` skill and treat the rest of the message as the author's notes for the merge request description.

Leia [docs/projeto.md](docs/projeto.md) para o objetivo, o estado e a próxima decisão. Aqui ficam só as regras.

## Ciência

- **Generalização.** Nenhuma regra por hospital, tabela, valor ou conjunto dentro de `healthbench/`. Dialeto, permissões e acesso ficam em `adapters/`. Dados e avaliadores ficam em `evaluation/`.
- **Isolamento.** Nunca passe gabaritos, IDs, famílias, dicas do avaliador ou resultados de avaliação à geração, à indução ou à revisão.
- **Um componente é uma opção da configuração**, nunca uma cópia do agente. Toda ideia nova entra em `components/`, `config.py` e `ablation/components.csv`.
- **Proveniência.** Distinga o que o esquema declara, o que os dados mostram, o que o modelo infere e o que a documentação define. Sem evidência, preserve a abstenção.
- **Decisão.** Aplique a [regra](docs/protocolo.md#regra-de-decisão) sem mudá-la depois de ver o resultado. Relate ganhos, perdas, recusas, falhas e custo. Nunca apresente correção orientada pelo gabarito como melhoria medida.
- **Coleta paga exige autorização** para dados, modelo, escopo e valor. Uma proposta em `decisoes.md` não autoriza nada.

## O que atualizar

| Quando | Atualize |
|---|---|
| Mudou código | Testes |
| Terminou uma medição | `results/`, e rode `python3 -S -m ablation.report --write` |
| Tomou uma decisão | `docs/decisoes.md`, a linha em `ablation/components.csv` e o estado em `docs/projeto.md` |
| Mudou uma conclusão | O artigo |

Não edite tabelas geradas nem o painel à mão. Não repita números em outros documentos.

## Conferir

```bash
.venv/bin/python -m pytest -q -m "not integration"
```

```bash
ruff check . && ruff format --check .
```

Com os dados instalados, rode também `pytest -m integration`. Mudou prompt, catálogo ou recuperação? Rode `python -m ablation.replay`. Uma diferença intencional pede outro nome de configuração.

## Artigo

O original fica no Solaris e o [espelho](paper/generalization/main.tex) no Git. Compare os dois antes de editar, preserve edições manuais e confira com `cmp` depois.

```bash
solaris="$HOME/Library/Mobile Documents/com~apple~CloudDocs/Solaris/Papers/Towards Self-Adapting Text-to-SQL Agents for Healthcare — Autonomous Schema Discovery, Semantic Grounding and Cross-Database Generalization"
```

```bash
python3 paper/build.py
```

Só entram resultados com fonte em `results/` ou em link permanente. Não preencha autoria, aprovação ética ou avaliação independente por suposição. Referências só no BibTeX.

## Git e privacidade

- O repositório é público. Não publique credenciais, `.env`, dados brutos, bancos, logs, perguntas reais, previsões, planos de consulta, relatórios privados ou conteúdo identificável. `data/` e `runs/` ficam fora do Git, e nada em `runs/` é apagado sem autorização do autor.
- Ao concluir uma mudança, faça commit e push para `main`, salvo orientação diferente. Selecione os arquivos com `git add -- <caminhos>`, revise `git diff --cached`, nunca force o push e confira o SHA remoto.
- Uma sessão por vez altera a `main`. Preserve trabalho concorrente.
