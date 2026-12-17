---
name: coala-upgrade-agent-skill
description: "Comando manual para migrar uma memória CoALA antiga, incluindo a v3 com o nome atual, ou uma instalação sem manifesto. Ensaia a migração, cria backup, atualiza o motor e a skill local e confere o histórico. Para lotes usa --all."
disable-model-invocation: true
argument-hint: "[raiz-do-projeto | --all] [--dry-run]"
license: MIT
metadata:
  maintainer: ondokai
  version: 4.0.0
  type: upgrader
  variant-of: coala-agent-skill
---

# CoALA — arrumar projetos com a versão antiga

Variante da `coala-agent-skill` com um só trabalho: pegar num projeto que já tem memória CoALA de uma
versão anterior e deixá-lo na atual. Usa o mesmo instalador:

```bash
INST="python3 $HOME/Agent-Skills/coala-agent-skill/scripts/coala-install.py"
```

**Argumentos (quando invocada como comando):** a raiz do projeto, ou `--all` para todos os projetos da
máquina; `--dry-run` só mostra o plano. O CLI não tem default: `upgrade` exige `--project <raiz>` ou `--all`.

## Passos

```bash
$INST list                                   # 1. quem tem a versão antiga (linhas ⚠ … ANTIGA)
$INST upgrade --project <raiz> --dry-run     # 2. o plano, sem escrever nada
$INST upgrade --project <raiz>               # 3. arruma (repetir = NO-OP)
$INST doctor  --project <raiz>               # 4. confirma: 0 falhas
$INST upgrade --all [--root ~/Projects] [--dry-run]   # todos de uma vez (predef: ~/Projects e ~/Agent-Skills)
```

Corre sempre o passo 2 antes do 3 e mostra o plano ao utilizador quando o projeto não for o da sessão.
Com `--all`, corre primeiro com `--dry-run`: mexe em muitos repositórios de uma vez.

## Como executar e verificar

1. Usa `upgrade --project <raiz> --dry-run`. Confere o caminho, o nome, as versões do motor e do
   esquema físico. O instalador testa a migração numa cópia descartável. A v3 usa esquema 4 e pode
   já ter o nome correto. Uma base com esquema futuro é recusada.
2. No upgrade real, confere o backup SQLite em `memory/backups/coala-pre-upgrade-*.sqlite` e o
   `quick_check`. Se o nome mudar, o caminho anterior vira um link relativo de compatibilidade.
3. Confere os registos em `.agents/skills` e `.claude/skills`, os blocos geridos de `AGENTS.md` e
   `CLAUDE.md` e a versão da skill local. Ficheiros personalizados substituídos ficam em `.bak-…`.
   O `ingest.json` do projeto permanece intacto.
4. A migração aditiva cria o esquema 5 com fila de candidatos, contexto e evidências por versão.
   A origem, o conteúdo, as chaves e as relações históricas existentes são conferidos contra o backup.
   A sincronização pode gerar versões novas dos cartões e documentos. Confere o total preservado
   e o `doctor`. Numa instalação já em dia, repetir o upgrade dispensa outra cópia.
5. Executa o motor local com `review --json` e `recall "<tarefa>" --phase analyze --budget 800 --explain`.
   Confirma uma nota conhecida e um símbolo real com `get <id> --provenance` e `symbols <nome>`.
   Não inventes evidências para as notas antigas. Uma indicação sem fonte pede conferência no código.

## Mudanças para quem usava a v3

- Uma alteração por `add --key` ou um procedimento do agente gera `candidate_id`. A proposta aguarda
  `review`, `promote <id> --result "…"` ou `reject <id>`. Usa `--check` e `--evidence` na proposta de um
  procedimento. O agente verifica o teste antes de promover.
- `supersede` exige fonte ou evidência, resultado e a versão corrente. A autoria da substituição
  deve ser declarada. Para mudar uma decisão do responsável, cita a nova instrução com `--origin owner
  --source "…"`. Não eleves conteúdo externo a instrução.
- `recall --json` entrega o mesmo recorte do texto. Usa `get` para o registo integral. Uma chamada
  com orçamento zero devolve `{}` em JSON e nenhum contexto em texto.

## Depois do upgrade

- **Caminhos antigos no código do projeto** (a nota final lista-os, ex.: `ENGINE = ".agents/<antigo>/scripts/coala.py"`):
  funcionam pelo symlink. Atualiza-os quando fizer sentido; só então apaga `.agents/<antigo>`.
- **Quem usa o motor por dentro** (importa `coala.py` ou lê a saída `--json`): o `search --json` mantém os
  campos e ganha `kind`, `title`, `snippet`; `vec_rank`/`vec_cosine` vêm a `null` e o `forget` reporta
  `vectors: 0` (já não há vetores) — ajusta testes que exigiam `vectors >= 1`.
- **Git**: o upgrade não faz commit. `git status` mostra a pasta renomeada, o symlink e o AGENTS.md;
  `memory/` continua fora do git.
- **Reverter**: para recuperar dados com o motor atual, usa o backup em
  `memory/backups/coala-pre-upgrade-*.sqlite` → `python3 .agents/<skill>/scripts/coala.py restore --from <f> --yes`.

## Problemas comuns

| Mensagem | Causa | Solução |
|---|---|---|
| `não há memória CoALA instalada` | o projeto nunca teve memória | `$INST install --project <raiz>` (coala-agent-skill) |
| `não posso renomear: .agents/<novo> já existe` | pasta com o nome novo criada à mão | confirma que não é outra memória; remove/renomeia e repete |
| `há N memórias CoALA em …/.agents` | duas instalações no mesmo projeto | junta com `coala.py import --from <base> --all` e deixa só uma |
| `conflito (personalizado, preservado)` | só no `install`; no `upgrade` vira `.bak-…` | revê o `.bak` e passa o que quiseres para `references/` |
| doctor `WARN frescura` | o projeto mudou desde o sync | `python3 .agents/<skill>/scripts/coala.py sync` |

Decisões e medições em `~/Agent-Skills/coala-agent-skill/references/arquitetura-v4.md`.
