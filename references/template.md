# Template da skill por projeto — anatomia e origem

Fonte do template: `templates/project-skill/SKILL.md.tmpl` (renderizado pelo instalador) + os
ficheiros geridos (`scripts/coala.py`, `references/schema.md`, `memory/.gitignore`).

## Anatomia

```
.agents/<projeto>-coala-agent-skill/
├── SKILL.md              frontmatter: name = pasta · description "Use SEMPRE durante o desenvolvimento…"
├── coala.json            manifesto {project, skill, engine{version, sha256}, schema_version, git_policy, managed{…}}
├── ingest.json           {key_prefix, path_prefix, exclude, rules[], graph{entities, edges}}
├── scripts/coala.py      motor (resolve memory/ desta pasta sozinho)
├── references/schema.md  (+ notas do projeto, ex.: acervo.md)
└── memory/{coala.sqlite, .gitignore, backups/}
```

Marcadores do template: `{{SKILL}}`, `{{PROJECT}}`, `{{ENGINE_VERSION}}`, `{{RULES}}` (regras do
`ingest.json`), `{{REFS}}` (ficheiros em `references/`, descrição = 1.º cabeçalho),
`{{GIT_POLICY}}`, `{{INSTALLER}}`. O SKILL.md renderizado não tem datas → re-render idempotente.

Secções da skill local (v3 — curta de propósito, ~90 linhas): contrato (a memória é o ponto de entrada; o
código é a verdade) · puxar por níveis (map → recall → search/symbols/refs → get → ficheiro) · aprender (só
o que é durável, verificado e novo; `--key`; citar ficheiros) · regras de ouro · material do projeto ·
manutenção · referências locais. O resto dos comandos está em `coala.py --help`: uma skill compacta é
mais usada e mais barata do que uma exaustiva (`pesquisa-2026-10.md` §4.1).

## Derivação a partir da implementação de referência (ondokai)

`/home/ondokai/Projects/ondokai/.agents/skills/ondokai-agent-skill/` provou o padrão "memória CoALA
dentro do projeto" (conversão de 2026-09-24: 52 testes, auditoria 5 FRESH · 549 · 0, bancada de 10
missões cegas). O template generaliza-o para **Python 3 stdlib**, sem as partes de router:

| ondokai (Node + better-sqlite3) | Template genérico (Python stdlib) |
|---|---|
| `coala-engine.cjs` (`--dispatch/--skill/--domain/--search/--learn`) | `scripts/coala.py` (`recall/search/graph/add/supersede/ingest/…`) |
| `schema-coala.sql` + `knowledge/SCHEMA-CoALA.md` | DDL no motor + `references/schema.md` (v4) |
| `knowledge/ondokai-memory.db` | `memory/coala.sqlite` (0700/0600, WAL) |
| `knowledge/ondokai-memory.canonical.json` (dump só para diff) | `export --format jsonl` → `memory/coala.canonical.jsonl` (política `track-dump`) |
| `coala-check-updates.cjs` (frescura SQLite × git) | `doctor` → `ingest_sources` (sha256 por ficheiro + `git_commit`) |
| `migrate-json-to-sqlite.cjs` | `import --from <base>` (preserva histórico) e `ingest` (material) |
| "Esteira de recuperação progressiva" por camadas com orçamento | ciclo orientar (`recall --budget`) → recuperar (`search`/`graph`) |
| "Regra de janela de contexto" (proibido ler a base/dump inteiros) | idem no SKILL.md gerado + portão de 48 KB |
| `tests/*.test.cjs` | `coala.py --selftest` (80) + `coala-install.py --selftest` (27) |
| proveniência Git por objeto (`hash_commit`, `source_paths`, `freshness`) | `source` + `ingest_sources.git_commit` + nota de proveniência por registo |
| tabela de despacho (56 regras) + 39 habilidades, à data da conversão (2026-09-24) — **router do monorepo** | fora do âmbito: a skill local é memória, não router |

O ondokai **mantém** a sua topologia (`.agents/skills/ondokai-agent-skill`, Node) — veredito "não
mexer": ~40 documentos, AGENTS.md/CLAUDE.md e `scripts/test-llm-prompt-paths.sh` citam esses caminhos. O
instalador deteta essa topologia (`coala-engine.*`, `schema-coala.sql`, `knowledge/*-memory.db`) e
recusa-se a instalar por cima. Alias opcional e não destrutivo, só se o dono quiser aderir à convenção
de nomes: `ln -s skills/ondokai-agent-skill .agents/ondokai-coala-agent-skill` (não aplicado).
