# Consolidação da memória interna em CoALA — 2026-09-27

Decreto executado: **"mudar toda a memória interna para CoALA, deletando todas as skills que
são em relação a memória e centralizando tudo no CoALA"** — de começo ao fim, com verificação.

## Estado final (a uma linha)

**Uma única memória: CoALA/SQLite local por projeto.** Toda a memória interna das skills
(`LEARNINGS.md`) foi migrada para as bases CoALA locais; todas as skills de memória foram
deletadas; as instruções vivas de todas as skills repontam para `coala.py add`. **34 memórias
locais · doctor 0 falhas em todas.**

## 1. Memória migrada (LEARNINGS.md → bases CoALA locais)

| Repo/projeto | LEARNINGS | Como entrou |
|---|---|---|
| `Agent-Skills/comfyui-agent-skill` (18 skills) | 18 | `add` episódico (chave `learnings/<skill>`) — o `ingest` não alcança `.agents/**` (DEFAULT_EXCLUDES anti-auto-ingestão) |
| `Agent-Skills/motion-agent-skill` | 2 | `ingest` (regra `learnings`, episódica) |
| `Agent-Skills/browser-controll` · `presentation-script-agent-skill` · `jev-agent-skill` · `cloudflare-agent-skill` · `godaddy-agent-skill` | 5 | `ingest` episódico |
| `Agent-Skills/config-agent-skills` | 1 | já ingerido em 2026-09-26 (re-assentado) |
| `Projects/config` (29 + 1 via symlink) · `website` (10) · `prompt-builder` (3) · `presentation-generator` (4) · `model-selector-ink` (4) · `game-ai-engine` (3) | 53 | `add` episódico (chave `learnings/<skill>`, fonte = path) |
| `Projects/deepseek-harness-mobile/docs/ux/LEARNINGS.md` | 1 | `ingest` (regra `docs/**`) |
| `Agent-Skills/macmini` | 1 | `ingest` (regra `learnings`, episódica) |
| **Total** | **81 ficheiros** | todos com proveniência `agent` e tags `learnings,evolucao,historico,<skill>` |

Todos os `LEARNINGS.md` ficaram em disco como **fonte histórica**, com marcador no topo:
**"MEMÓRIA APOSENTADA (2026-09-27) … não escrever mais aqui; aprendizado novo vai para
`coala.py add`"**. Nada foi apagado.

## 2. Skills de memória DELETADAS (28 diretórios + 1 pasta pendente)

| Skill | Onde estava | Nota |
|---|---|---|
| `coala-memoria-material` | `~/Agent-Skills/` | pendência do dono de 2026-09-26 — concluída |
| `meta-consolidation` + `meta-evolution` | `comfyui-agent-skill/.claude/skills/` e `.agents/skills/` (+ symlinks em `~/.agents/skills/`) | GC/aprendizado sobre LEARNINGS |
| `meta-skill-consolidate` + `meta-skill-evolution` | 14 projetos: `config`, `website`, `quiet-que` (+ worktree `quiet-que.worktrees/remove-auto-in`), `GitCraque`, `3blue1brown`, `demovid`, `explainer`, `game-ai-engine`, `huu-pipe`, `isometric-maker`, `model-selector-ink`, `modernizacao-acesso-web`, `newsletter-crawler`, `presentation-generator`, `prompt-builder`, `trackscribe` | mesma maquinaria de memória |
| `consolidating-skills` + `evolving-skills` | `ghost-writer`, `leet-code-rpg` | cópias RENOMEADAS da mesma maquinaria (achadas por fingerprint de descrição, não por nome) |

Varredura final por nome **e** por fingerprint de descrição: **0 skills de memória restantes**.

## 3. Centralização (referências repontadas)

- **182 ficheiros vivos** (SKILL.md, catalog.md, AGENTS.md, CLAUDE.md) repontados: tokens
  `meta-skill-evolution`/`meta-skill-consolidate`/`meta-evolution`/`meta-consolidation`/
  `evolving-skills`/`consolidating-skills` → "memória CoALA local (`coala.py add`)"; "passo de
  evolução"/"`<evolution>`" → "registo de aprendizado na memória CoALA local"; instruções de
  escrita em `LEARNINGS.md` → `coala.py add --type episodic`. **16 linhas de skill morta
  removidas dos catálogos.** Verificação: **0 referências mortas** em documentos vivos
  (excluídos de propósito: `ondokai` — topologia própria, "não mexer" — e os docs históricos
  desta skill).
- **Memórias CoALA locais criadas/instaladas** em todos os projetos com memória interna ou
  maquinaria de memória: `t-8000`, `config`, `website`, `prompt-builder`, `presentation-generator`,
  `model-selector-ink`, `game-ai-engine`, `deepseek-harness-mobile`, `quiet-que`, `GitCraque`,
  `3blue1brown`, `demovid`, `explainer`, `huu-pipe`, `isometric-maker`, `modernizacao-acesso-web`,
  `newsletter-crawler`, `trackscribe`, `ghost-writer`, `leet-code-rpg` + os 8 repos de skills
  (`comfyui`, `motion`, `browser-controll`, `presentation-script`, `jev`, `cloudflare`, `godaddy`,
  `macmini`, `config-agent-skills`) — total **34 memórias**, `doctor` **0 falhas em todas**
  (inventário vivo: `python3 coala-install.py list`).
- `ingest.json` por projeto com proveniência diferenciada (repo/agentes → `agent`; deep research
  web → `untrusted`; intenção do operador → `owner`). Exclusões deliberadas: `logs/**` (browser-controll),
  `references/upstream/**` (cloudflare, terceiros já destilados), `.jcode/skills/**` do t-8000
  (material runtime do agente pentest, progressive disclosure).

## 4. Salvaguardas (antes de qualquer deleção)

| Backup | Conteúdo |
|---|---|
| `~/Agent-Skills/_backup-pre-consolidacao-memoria-coala-20260927-060501.tar.zst` | coala-memoria-material (com `.git`), meta-consolidation/meta-evolution (2 árvores), 26 LEARNINGS, 3 catálogos, manifesto de symlinks |
| `…-parte2-20260927-062424.tar.zst` | 5 pares `meta-skill-*`, 55 LEARNINGS de projetos, catálogos |
| `…-parte3-20260927-062931.tar.zst` | 12 pares `meta-skill-*` restantes (66 entradas) |
| `…-parte4-20260927-063335.tar.zst` | `consolidating-skills`/`evolving-skills` (ghost-writer, leet-code-rpg) + catálogos |

Todos 0600. Regra respeitada: **nada destrutivo sem rede** — os conteúdos deletados estão
integralmente nestes backups; `LEARNINGS.md` mantidos como fonte; expiração por supersessão
(ex.: `context-armor`) marca `expired`, nunca apaga.

## 5. Verificações

- `coala-install.py doctor` em **34/34** memórias: `RESULTADO: SAUDÁVEL · 0 falha(s)` (restaram
  alguns `WARN` de frescura de material pré-existente não relacionado; assentados os causados
  por esta migração).
- `grep` de referências mortas em documentos vivos: **vazio** (tokens das skills deletadas,
  "passo de evolução", escritas em `LEARNINGS.md`).
- `find` de skills de memória por nome e por fingerprint: **vazio**.
- Recuperação provada: `search --tags learnings` devolve os aprendizados migrados (ex.: comfyui
  `#303 episodic · fonte: .agents/skills/knowledge-image-masking/LEARNINGS.md`).

## 6. Reverter

Tudo está nos 4 backups (`tar --zstd -xpf <backup> -C ~`) + o git de cada repo (as edições
vivas são working tree por commitar). As bases CoALA criadas ficam em
`.agents/<p>-coala-memory-agent-skill/memory/` (fora do git) e podem ser removidas com o
diretório da skill.

## 7. Regras que passam a valer (em toda a máquina)

1. **Uma memória por projeto: CoALA local.** Sem memória global; sem `LEARNINGS.md` como destino
   de escrita; sem skills de memória (foram deletadas — não recriar).
2. **Aprender** = `python3 .agents/<p>-coala-memory-agent-skill/scripts/coala.py add --type
   episodic|semantic|procedural --content "…" --key "<assunto>"` (fim de tarefa).
3. **Orientar/recuperar** = `recall "<tarefa>" --budget 1500` / `search "<termos>" --limit 5`.
4. **Propostas de skill nova** (antes em `meta-skill-evolution`) = diff git para revisão humana +
   registo na memória CoALA local.
5. **Manutenção** (antes em `meta-consolidation`) = supersessão por `--key` (nada se apaga) +
   `doctor`/`backup` regulares.