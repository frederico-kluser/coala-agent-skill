# Migração 2026-09-26 — fusão das skills CoALA e fim da memória global

Registo do que foi feito, com as verificações que provam **zero perda**, e de como reverter.

## Estado anterior

- Duas skills globais sobrepostas, ambas registadas nos 12 skill roots (24 symlinks):
  `coala-agent-skill` (motor v1, memória global) e `coala-memoria-material` (acervo + guia de consulta).
- Memória global `~/.coala-memory/coala.sqlite`: **4791 registos** (4788 ativos · 3 suplantados),
  6156 chunks, 37 entidades / 51 arestas. Checksum dos ativos (chave + sha256 do conteúdo, ordenado):
  `7dae2a150b0ab9e92d2db668a28e1d87ce17610e512d4f566af17f6f405b145f`.

## Decisões

1. **Uma só skill global: `coala-agent-skill`**, agora só instalador/configurador. O nome foi mantido
   porque já estava registado nos 12 roots e no catálogo; o `link-skill-global.sh --check` continua verde.
2. **`coala-memoria-material` absorvida e desregistada.** A fundamentação passou a
   `references/fundamentacao-coala-sqlite.md` (byte a byte, sha256 `050e6b80…`) mais `base-tecnica.md`
   (origem declarada). O `acervo.md` foi para a skill local do auto-neural-networking. O
   `ingest-acervo.py` foi generalizado como `coala.py ingest` + `ingest.json`. O `link-skill-global.sh`
   duplicado foi descartado e acrescentou-se o `unlink-skill-global.sh`.
3. **Não existe memória global.** O motor v2 deixou de ter fallback global (sem instalação → exit 3).
   A base antiga foi **arquivada só-leitura** e o conteúdo foi distribuído pelos projetos a que pertence.
4. **ondokai: não mexer** (veredito do prompt). Nada foi escrito nesse projeto e o instalador
   recusa-se a instalar lá. O alias opcional `.agents/ondokai-coala-memory-agent-skill` **não** foi criado.

## Salvaguardas (feitas antes de qualquer alteração)

| Salvaguarda | Onde | Verificação |
|---|---|---|
| Backup da fusão | `~/Agent-Skills/_backup-pre-fusao-coala-20260926-102442.tar.zst` (0600) | contém as 2 skills com `.git` (37 ficheiros da material), 24 symlinks, snapshot da base global pela API de backup e o `catalog.md`; checksum da base = `7dae2a15…`; o git da skill removida restaura limpo (`dbd17ad`) |
| Arquivo da base global | `~/.coala-memory-arquivo/coala-global-20260926.sqlite` (0400, `journal_mode=DELETE`) | `integrity_check ok`, 4791 registos, checksum `7dae2a15…` |
| Ficheiros originais | `~/.coala-memory-arquivo/original/coala.sqlite{,-wal,-shm}` | movidos intactos (rename) |
| Symlinks da skill removida | `~/Agent-Skills/.link-backups/20260926-105110/` (12) | `unlink-skill-global.sh coala-memoria-material --check` verde |

## Destino dos 4791 registos

| Grupo (antiga base global) | Registos | Destino | Prova |
|---|---|---|---|
| Acervo do **auto-neural-networking**: relatório (67), docs/correções/fichas (34), script + manifesto (2), texto dos 42 PDFs (4609) | 4712 | memória local `…/auto-neural-networking/.agents/auto-neural-networking-coala-memory-agent-skill/` via `import --key-prefix acervo/auto-neural-networking/` | assinatura completa (chave, tipo, origem, `recorded_at`, validade, fonte, tags, sha256 do conteúdo, estado) **igual**: `b23a00bc…`; `ingest --dry-run` = 4712 iguais; `ingest` = NO-OP; doctor 0/0 |
| Sessões do **Context Armor** (ids 5–20: pipeline, IDs/URLs de infra, GoDaddy, gateway, localização de credenciais, deploy, contas/D1, fluxo de explainers, e os 2 registos sobre as skills globais criadas nessa sessão) | 16 (2 suplantados) | memória local `…/context-armor/.agents/context-armor-coala-memory-agent-skill/` via `import --ids 5-20` | assinatura **igual**: `800cba57…`; cadeias 9→20 e 13→19 religadas |
| **Fundamentação** CoALA/SQLite | 59 | não é memória de projeto: é a base técnica da ferramenta → `references/fundamentacao-coala-sqlite.md` | segmentar o ficheiro reproduz **exatamente** os 59 registos |
| **Demonstração** do motor v1 (ids 1–4: "API de pagamentos porta 8080→8081", deploy do worker de cache, `wrangler deploy` em `/srv/api` — os exemplos do SKILL.md antigo) | 4 | só no arquivo e no backup: dados fictícios não poluem projetos reais | presentes no arquivo |
| **Total** | **4791** | 4712 + 16 + 59 + 4 | ✓ |

Grafo (37 entidades / 51 arestas): 22/23 do acervo foram para o auto-neural-networking (declaradas
no `ingest.json`, com os mesmos nomes, tipos e relações). 11/25 da fundamentação (CoALA, SQLite, FTS5,
sqlite-vec, RRF, context cliff, Letta, MemGPT, OpenClaw, LANTERN, "CoALA e SQLite") e 4/3 da
demonstração ficam no arquivo.

O context-armor recebeu também o seu material (`ingest.json`: README, `docs/**/*.md`) com proveniência
diferenciada: respostas do dono = `owner`, resultados de deep research compilados da web = `untrusted`,
análise e controlo = `agent` (4443 segmentos, re-ingestão NO-OP).

## O que mudou, ficheiro a ficheiro (para revisão humana)

- `~/Agent-Skills/coala-agent-skill` (git, **não commitado** — `git -C … status` / `git diff`):
  `SKILL.md` (memória global → instalador) · `scripts/coala.py` v1→v2 (resolução local, esquema v2,
  `where/doctor/backup/restore/import/ingest`, `export --format jsonl`, `--any-tags`, 43 selftests) ·
  novos `scripts/coala-install.py`, `scripts/unlink-skill-global.sh`, `templates/project-skill/SKILL.md.tmpl`,
  `references/{base-tecnica,fundamentacao-coala-sqlite,instalar,migrar,template}.md`, `.gitignore` ·
  atualizados `references/{schema,coala}.md`.
- `~/Agent-Skills/coala-memoria-material`: desregistada dos 12 roots e fora do catálogo (já não é skill ativa).
  **Pendente (dono):** apagar a pasta — `rm -rf ~/Agent-Skills/coala-memoria-material` (o agente não pode
  apagar o diretório de trabalho da própria sessão; o conteúdo completo, com `.git`, está no backup).
- `~/Projects/config/.agents/skills/catalog.md`: as 2 linhas CoALA passaram a 1 (sem commit; o repositório
  já tinha outras alterações por commitar, que não foram tocadas).
- `~/Projects/auto-neural-networking` e `~/Projects/context-armor`: novos `.agents/<p>-coala-memory-agent-skill/`
  e symlinks `.agents/skills/…` e `.claude/skills/…`; no context-armor, bloco `coala-memory` no fim do `AGENTS.md`
  (fora do bloco do Next.js). Sem commits; `memory/` ignorado pelo git.
- `~/.coala-memory/` deixou de existir (conteúdo em `~/.coala-memory-arquivo/`).

## Reverter

```bash
# skill removida + catálogo (a partir do backup) e re-registo nos 12 roots
# (atenção: o catalog.md do backup é o de 2026-09-26 10:24 — compara antes com `git diff` no config)
tar --zstd -xpf ~/Agent-Skills/_backup-pre-fusao-coala-20260926-102442.tar.zst -C ~ \
    Agent-Skills/coala-memoria-material Projects/config/.agents/skills/catalog.md
bash ~/Agent-Skills/coala-memoria-material/scripts/link-skill-global.sh
# memória global antiga
mkdir -m 700 ~/.coala-memory && cp -p ~/.coala-memory-arquivo/original/coala.sqlite* ~/.coala-memory/
# motor/skill global anteriores
git -C ~/Agent-Skills/coala-agent-skill stash -u     # ou: checkout -- . && clean -n (rever antes)
# memórias locais: ver instalar.md §10
```

## Repetir/validar (tudo idempotente)

```bash
ARQ=~/.coala-memory-arquivo/coala-global-20260926.sqlite
cd ~/Projects/auto-neural-networking && python3 .agents/auto-neural-networking-coala-memory-agent-skill/scripts/coala.py \
  import --from $ARQ --key-prefix acervo/auto-neural-networking/     # → importados=0 · já presentes=4712
cd ~/Projects/context-armor && python3 .agents/context-armor-coala-memory-agent-skill/scripts/coala.py \
  import --from $ARQ --ids 5-20                                      # → importados=0 · já presentes=16
python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py list
```
