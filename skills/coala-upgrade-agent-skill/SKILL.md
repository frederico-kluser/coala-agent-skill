---
name: coala-upgrade-agent-skill
description: "Arruma projetos que têm a versão ANTIGA da memória CoALA — pasta com nome antigo (`<projeto>-coala-memory-agent-skill`, `<projeto>-memory-agent-skill` ou `<projeto>-agent-skill` sem a técnica), motor 1.x/2.x, busca com vetores hashing, sem catálogo de código — e deixa-os na versão atual: `.agents/<projeto>-coala-agent-skill/`, motor v3 (BM25F, mapa do código, divulgação progressiva), com backup e sem perder um registo. Use SEMPRE que o pedido for atualizar, migrar, arrumar ou consertar uma memória CoALA já instalada: 'atualiza a memória coala deste projeto', 'arruma a skill coala antiga', 'migra para o nome novo', 'o doctor diz nome antigo', 'upgrade da coala', 'atualiza todos os projetos com coala'. NÃO instala de raiz num projeto sem memória (isso é a coala-agent-skill) e NÃO guarda nem recupera memórias (isso é a skill local do projeto)."
argument-hint: "[raiz-do-projeto | --all] [--dry-run]"
license: MIT
metadata:
  maintainer: ondokai
  version: 3.0.0
  type: upgrader
  variant-of: coala-agent-skill
---

# CoALA — arrumar projetos com a versão antiga

Variante da `coala-agent-skill` com um só trabalho: pegar num projeto que já tem memória CoALA de uma
versão anterior e deixá-lo na atual. Usa o mesmo instalador:

```bash
INST="python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py"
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

## O que o upgrade faz (por esta ordem)

1. **Backup** da base → `memory/backups/coala-pre-upgrade-<data>.sqlite` (API de backup do SQLite).
2. **Nome novo**: `.agents/<antigo>` → `.agents/<projeto>-coala-agent-skill` — a técnica (`coala`) faz parte
   do nome. Fica um **symlink do nome antigo** para a pasta nova: scripts e documentos que citam o caminho
   antigo continuam a funcionar.
3. **Registos** em `.agents/skills/` e `.claude/skills/`: saem os do nome antigo (e os pendurados), entra o novo.
4. **AGENTS.md / CLAUDE.md**: os caminhos `.agents/<antigo>` passam ao nome novo e o bloco gerido é trocado
   pelo atual (curto: recall → search/symbols/get → add).
5. **Motor, SKILL.md e schema.md** atuais. Um ficheiro gerido que tinha sido personalizado fica em `.bak-<data>`.
6. **Base**: esquema migrado (aditivo), índice refeito em BM25F, vetores das v1–2 largados, ficheiro compactado.
7. **Sync**: documentos do `ingest.json` + **catálogo de código** (símbolos com linha, referências, importância).
8. **Doctor** final e a lista dos ficheiros do projeto que ainda citam o caminho antigo.

Nenhum registo de memória é apagado nem reescrito. O `ingest.json` é do utilizador e não é tocado.

## Depois do upgrade

- **Caminhos antigos no código do projeto** (a nota final lista-os, ex.: `ENGINE = ".agents/<antigo>/scripts/coala.py"`):
  funcionam pelo symlink. Atualiza-os quando fizer sentido; só então apaga `.agents/<antigo>`.
- **Quem usa o motor por dentro** (importa `coala.py` ou lê a saída `--json`): o `search --json` mantém os
  campos e ganha `kind`, `title`, `snippet`; `vec_rank`/`vec_cosine` vêm a `null` e o `forget` reporta
  `vectors: 0` (já não há vetores) — ajusta testes que exigiam `vectors >= 1`.
- **Git**: o upgrade não faz commit. `git status` mostra a pasta renomeada, o symlink e o AGENTS.md;
  `memory/` continua fora do git.
- **Reverter**: `git checkout`/`git stash` repõe os ficheiros versionados; a base anterior está em
  `memory/backups/coala-pre-upgrade-*.sqlite` → `python3 .agents/<skill>/scripts/coala.py restore --from <f> --yes`.

## Problemas comuns

| Mensagem | Causa | Solução |
|---|---|---|
| `não há memória CoALA instalada` | o projeto nunca teve memória | `$INST install --project <raiz>` (coala-agent-skill) |
| `não posso renomear: .agents/<novo> já existe` | pasta com o nome novo criada à mão | confirma que não é outra memória; remove/renomeia e repete |
| `há N memórias CoALA em …/.agents` | duas instalações no mesmo projeto | junta com `coala.py import --from <base> --all` e deixa só uma |
| `conflito (personalizado, preservado)` | só no `install`; no `upgrade` vira `.bak-…` | revê o `.bak` e passa o que quiseres para `references/` |
| doctor `WARN frescura` | o projeto mudou desde o sync | `python3 .agents/<skill>/scripts/coala.py sync` |

Fundamentação das mudanças da v3 (pesquisa + medições): `~/Agent-Skills/coala-agent-skill/references/pesquisa-2026-10.md`.
