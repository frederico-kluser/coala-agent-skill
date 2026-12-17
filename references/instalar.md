# Instalar a memória + catálogo CoALA local num projeto — guia completo

```bash
INST="python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py"
```

## 1. O que fica instalado

Uma memória **por projeto**, sempre em `<projeto>/.agents/<projeto>-coala-agent-skill/`
(`<projeto>` = nome da pasta normalizado: minúsculas, `[a-z0-9-]`; `--name` para outro nome).

| Caminho | Dono | Papel |
|---|---|---|
| `SKILL.md` | instalador (gerido) | skill local que os agentes chamam durante o desenvolvimento |
| `scripts/coala.py` | instalador (gerido) | motor vendorizado, cópia exata do motor global |
| `references/schema.md` | instalador (gerido) | esquema, índice BM25F, catálogo de código |
| `memory/.gitignore` | instalador (gerido) | política git |
| `coala.json` | instalador | manifesto (versão do motor, sha256 dos geridos, política git, datas) |
| `ingest.json` | **utilizador** | fontes do material do projeto (criado uma vez; nunca reescrito) |
| `references/*.md` extra | **utilizador** | notas do projeto (listadas automaticamente no SKILL.md) |
| `memory/coala.sqlite` | motor | a memória (0600, WAL) em `memory/` (0700); `memory/backups/` |
| `.agents/skills/<skill>`, `.claude/skills/<skill>` | instalador | symlinks relativos de registo |
| bloco em `AGENTS.md`/`CLAUDE.md` | instalador | só se o ficheiro existir (ou `--agents-md create`) |

"Gerido" = o instalador escreveu-o e guarda o seu sha256 no manifesto. Se o ficheiro estiver
intacto, é atualizado; se foi personalizado, é **preservado** (conflito reportado); `--force` substitui
guardando `<ficheiro>.bak-<timestamp>`.

## 2. Pré-requisitos

`python3` ≥ 3.8 com SQLite **FTS5** (obrigatórios; falta → exit 3). Opcionais com degradação
graciosa: `pdftotext` (senão regras `pdf` inativas) e `git` (senão sem verificação do `.gitignore` e o
catálogo de código percorre as pastas em vez de usar `git ls-files`). O instalador verifica tudo e
mostra-o no topo da saída.

## 3. Instalação passo a passo

```bash
cd /caminho/do/projeto
$INST install --project . --dry-run     # 1. plano (mkdir/write/init-db/symlink/AGENTS.md) sem escrever nada
$INST install --project .               # 2. instala e faz o 1.º sync (documentos + catálogo de código); repetir é NO-OP
$EDITOR .agents/<p>-coala-agent-skill/ingest.json   # 3. (opcional) ajustar fontes/proveniência
$INST install --project .               # 3b. re-renderiza o SKILL.md com as regras novas e sincroniza
$INST doctor --project .                # 4. verificação completa (secção 5)
```

`--no-sync` instala sem sincronizar (depois: `python3 .agents/<skill>/scripts/coala.py sync`).

Opções restantes: `--name <p>` (nome da skill ≠ pasta) · `--git-policy ignore|track-dump` ·
`--agents-md auto|skip|create` · `--no-register` (sem symlinks de registo) · `--force` (substitui geridos
personalizados; fica `.bak-<timestamp>`) · `--allow-foreign` (coexistir com memória CoALA estrangeira) ·
`--no-compat-link` (não deixar o symlink de compatibilidade do nome antigo).

Recusas de segurança: raiz do sistema ou home; projeto com memória CoALA própria noutra topologia
(ex.: ondokai — `--allow-foreign` para coexistir de propósito); segunda memória no mesmo projeto.
Num projeto com a **versão antiga**, o `install` faz o `upgrade` (secção 7).

## 4. `ingest.json` — o material do projeto

```json
{
  "key_prefix": "proj",
  "path_prefix": "",
  "exclude": ["docs/rascunhos/**"],
  "rules": [
    {"name": "readme", "include": ["README.md"], "mode": "markdown", "type": "semantic", "origin": "agent", "tags": "docs,readme"},
    {"name": "decisoes", "include": ["docs/adr/*.md"], "mode": "markdown", "type": "semantic", "origin": "owner", "tags": "adr,{stem}"},
    {"name": "research", "include": ["docs/research/R[0-9]*.md"], "mode": "markdown", "type": "semantic", "origin": "untrusted", "tags": "research,{stem}"},
    {"name": "runbooks", "include": ["scripts/*.sh"], "mode": "whole", "type": "procedural", "origin": "agent", "tags": "script"},
    {"name": "pdfs", "include": ["docs/**/*.pdf"], "mode": "pdf", "type": "semantic", "origin": "untrusted", "tags": "pdf,doc:{stem}"}
  ],
  "code": {"enabled": true, "include": [], "exclude": ["legacy/**"]},
  "graph": {"entities": [{"name": "API", "kind": "sistema"}], "edges": [["API", "usa", "SQLite"]]}
}
```

- `code`: o **catálogo de código é automático** (não precisa de regras): todos os ficheiros de código do
  repositório, respeitando o `.gitignore`, viram um cartão + símbolos com linha. `include`/`exclude` são
  globs; `enabled: false` desliga; `max_files` (4000) e `max_bytes` (400 KB) limitam a ENTRADA de novos
  ficheiros — cartões já vivos nunca expiram por caírem fora do teto. Um ficheiro apanhado
  por uma regra de documentos (ex.: `whole`) não é catalogado como código.

- `include`: globs relativos à raiz (com `**`, `[0-9]`); a **primeira regra** que apanha um ficheiro ganha
  (põe as específicas antes das genéricas). Exclusões padrão: `.git`, `node_modules`, `.agents`, `.claude`,
  `dist`, `build`, `.next`, `out`, `__pycache__`.
- `mode`: `markdown` (por cabeçalhos) · `text` (por parágrafos) · `whole` (ficheiro inteiro — scripts,
  manifestos) · `pdf` (por página, marcador `pág. N`). Segmentos ≤ 1200 caracteres. `max_bytes` por regra
  (predef. 2 MB para texto).
- `type` e `origin` seguem a taxonomia CoALA e de proveniência. **Regra**: escrito pelo operador → `owner`;
  escrito no repo/por agentes → `agent`; web, deep research compilada da web, PDFs e ferramentas de
  terceiros → `untrusted`; automação/manifestos → `system`.
- `tags`: CSV com `{stem}`, `{name}`, `{dir}`, `{rule}`.
- Chaves: `<key_prefix>/<path_prefix>/<ficheiro>#<segmento>` (estáveis). Mudar conteúdo **ou** tipo/origem/
  tags de uma regra gera nova versão por supersessão; segmentos/ficheiros que saem **expiram**.
- `python3 .agents/<skill>/scripts/coala.py sync --dry-run` mostra novos/iguais/atualizados/expirados sem escrever
  (`ingest` é o nome antigo do mesmo comando; `sync --full` relê tudo).

## 5. Verificação pós-instalação (checklist)

```bash
$INST doctor --project .                                        # 0 FAIL (avisos explicados com Solução)
COALA="python3 .agents/<p>-coala-agent-skill/scripts/coala.py"
$COALA where                                                    # "resolvida por: motor da skill local"
$COALA stats                                                    # contagens coerentes com o ingest
$COALA map                                                      # o catálogo: código, documentos, notas
$COALA recall "tema central do projeto" --budget 800            # notas + ponteiros para docs e código
git check-ignore -v .agents/<p>-coala-agent-skill/memory/coala.sqlite   # base ignorada (política ignore)
ls -l .agents/skills/ .claude/skills/                           # symlinks → ../(../.agents/)<skill>
```

O `doctor` do instalador cobre: convenção de nome, manifesto, ficheiros geridos (intactos/personalizados),
motor local × global, `ingest.json`, `.gitignore` e `git check-ignore`/`ls-files`, registo por symlinks,
bloco no AGENTS.md/CLAUDE.md (incluindo blocos **duplicados ou truncados** — o `install` repara e
deduplica); e, pelo motor local: runtime, nome da skill, permissões, WAL, `quick_check`, esquema
v5 e versão do índice, FTS5 `integrity-check`, chunks↔índice, órfãos, cadeia de supersessão, ≤ 1 versão
ativa por chave, proveniência, catálogo de código, âncoras das notas, contagens e **frescura**
(ficheiros × última sincronização).

## 6. Operação diária

É feita pela skill local (ver o `SKILL.md` gerado), por níveis: `map` (o que existe) → `recall` no início
de uma tarefa não trivial (notas + ponteiros) → `search`/`symbols`/`refs` → `get <id>` → abrir o ficheiro.
No fim, usa `propose`, `review` e `promote --result` para conhecimento novo e verificado. O `recall` e o `map` re-sincronizam
sozinhos quando o projeto muda; `review` lista o que consolidar. `--tags a,b` exige todas as tags;
`--any-tags a,b` basta uma; `--kind note|doc|code` escolhe a espécie.

## 7. Atualizar e arrumar versões antigas

Depois de mudar o motor ou o template nesta skill global: `$INST install --project <p>` em cada projeto
(`$INST list` mostra-os). O esquema migra de forma aditiva (`PRAGMA user_version`). Motor local com
alterações próprias é preservado (WARN no doctor) até `--force`.

Projetos com a **versão antiga** — pasta `<p>-coala-memory-agent-skill`, `<p>-memory-agent-skill` ou
`<p>-agent-skill` (sem a técnica), ou motores 1 a 3, mesmo com pasta atual — arrumam-se com o `upgrade` (skill
`coala-upgrade-agent-skill`):

```bash
$INST upgrade --project <p> --dry-run    # plano
$INST upgrade --project <p>              # backup → nome novo (+ symlink do antigo) → motor/SKILL.md/bloco →
                                         # esquema e índice → sync (catálogo de código) → doctor
$INST upgrade --all [--root ~/Projects] [--dry-run]
```

O `upgrade` aceita também `--name <p>` (fixar/normalizar o nome da skill durante o arrumo) e
`--no-compat-link` (sem symlink de compatibilidade). O `doctor` e o `list` aceitam `--json`
(saída para tooling); nos restantes comandos o `--json` é erro de uso (exit 2).

O ensaio faz a migração numa cópia descartável e recusa esquemas mais recentes. O motor 4 usa
esquema 5. Um projeto pré-manifesto com uma única instalação reconhecida entra no mesmo fluxo.
Após a migração o instalador confere os registos anteriores contra o snapshot. O `ingest.json`
continua a pertencer ao projeto. Usa `review` e `get <id> --provenance` para verificar decisões.
O `add` com texto novo na mesma chave gera uma proposta pendente. A ativação exige validação.
Ver `arquitetura-v4.md` e `schema.md`.

A base anterior fica em `memory/backups/coala-pre-upgrade-<data>.sqlite`, ficheiros geridos
personalizados em `.bak-<data>`, e o symlink `.agents/<antigo> → <novo>` mantém a funcionar os caminhos
que o projeto tenha escritos em código ou documentos (o upgrade lista-os). Repetir é NO-OP.

## 8. Backup e restauro

```bash
$COALA backup                          # memory/backups/coala-<UTC>.sqlite (API de backup, 0600, autónomo)
$COALA backup --out /algures/seguro.sqlite
$COALA restore --from memory/backups/coala-<UTC>.sqlite --yes   # guarda antes coala-pre-restore-<UTC>.sqlite
```

## 9. Política git

`ignore` (predefinida) ou `track-dump` (`--git-policy`). Em `track-dump` atualiza o dump com
`$COALA export --format jsonl --out .agents/<skill>/memory/coala.canonical.jsonl` e versiona-o.
Nunca versionar `coala.sqlite` (binário + WAL): o doctor falha se isso acontecer.

Em **CI ou clone fresco**, corre `$COALA sync` antes de qualquer verificação que pressuponha base
existente (`doctor`, `review`, busca): `memory/coala.sqlite` não é versionado e num clone não existe —
o `sync` semeia-a de forma offline e determinística (ingere o `ingest.json` e cataloga o código).

## 10. Remover (manual, reversível)

Não há comando de desinstalação — remoção é decisão humana:
1. `$COALA backup --out ~/algures/<p>-coala-final.sqlite`
2. apagar os symlinks `.agents/skills/<skill>` e `.claude/skills/<skill>` e o bloco `coala-memory` do AGENTS.md
3. mover `.agents/<skill>/` para fora do projeto (ou apagá-la, com o backup feito).

## 11. Problemas comuns

| Mensagem | Causa | Solução |
|---|---|---|
| `nenhuma memória CoALA local encontrada …` (exit 3) | projeto sem instalação, ou comando fora do projeto | `$INST install --project <raiz>` ou corre dentro do projeto |
| `há mais do que uma memória CoALA em …/.agents` (exit 2) | duas pastas de memória (com `coala.json`) | mantém uma; `--db` para escolher |
| doctor `WARN nome da skill` / `versão` | instalação de uma versão antiga | `$INST upgrade --project <p>` |
| nota com `⚠ <ficheiro> mudou desde que esta nota foi escrita` | o ficheiro citado mudou | confirmar no código; se a nota já não vale, `supersede <id> --source … --result … --content …` após validar |
| `o projeto já tem uma memória CoALA própria …` | topologia própria (ex. ondokai) | não instalar; `--allow-foreign` só de propósito |
| doctor `WARN frescura` | o projeto mudou desde a última sincronização | `$COALA sync` |
| doctor falha num clone fresco (base em falta) | base não versionada (política `ignore`) | `$COALA sync` antes de verificar |
| doctor `FAIL git ignora a base` | `.gitignore` alterado/removido | `$INST install --project <p>` repõe |
| doctor `FAIL uma versão ativa por chave` | escrita externa à base | confere o backup e usa `restore` para recuperar o estado íntegro |
| `conflito (personalizado, preservado)` | editaste um ficheiro gerido | mantém, ou `--force` (fica `.bak`) |
