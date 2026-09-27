# Instalar a memória CoALA local num projeto — guia completo

```bash
INST="python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py"
```

## 1. O que fica instalado

Uma memória **por projeto**, sempre em `<projeto>/.agents/<projeto>-coala-memory-agent-skill/`
(`<projeto>` = nome da pasta normalizado: minúsculas, `[a-z0-9-]`; `--name` para outro nome).

| Caminho | Dono | Papel |
|---|---|---|
| `SKILL.md` | instalador (gerido) | skill local que os agentes chamam durante o desenvolvimento |
| `scripts/coala.py` | instalador (gerido) | motor vendorizado, cópia exata do motor global |
| `references/schema.md` | instalador (gerido) | DDL canónico, RRF, fallback vetorial |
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
graciosa: `sqlite-vec` (senão fallback `hashing-256`), `pdftotext` (senão regras `pdf` inativas),
`git` (senão sem verificação do `.gitignore`). O instalador verifica tudo e mostra-o no topo da saída.

## 3. Instalação passo a passo

```bash
cd /caminho/do/projeto
$INST install --project . --dry-run     # 1. plano (mkdir/write/init-db/symlink/AGENTS.md) sem escrever nada
$INST install --project .               # 2. instala; repetir é NO-OP ("instalação já conforme")
$EDITOR .agents/<p>-coala-memory-agent-skill/ingest.json   # 3. (opcional) ajustar fontes/proveniência
$INST install --project .               # 3b. re-renderiza o SKILL.md com as regras novas
$INST install --project . --ingest      # 4. ingere o material (ou: python3 .agents/<skill>/scripts/coala.py ingest)
$INST doctor --project .                # 5. verificação completa (secção 5)
```

Recusas de segurança: raiz do sistema ou home; projeto com memória CoALA própria noutra topologia
(ex.: ondokai — `--allow-foreign` para coexistir de propósito); segunda memória no mesmo projeto.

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
  "graph": {"entities": [{"name": "API", "kind": "sistema"}], "edges": [["API", "usa", "SQLite"]]}
}
```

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
- `python3 .agents/<skill>/scripts/coala.py ingest --dry-run` mostra novos/iguais/atualizados/expirados sem escrever.

## 5. Verificação pós-instalação (checklist)

```bash
$INST doctor --project .                                        # 0 FAIL (avisos explicados com Solução)
COALA="python3 .agents/<p>-coala-memory-agent-skill/scripts/coala.py"
$COALA where                                                    # "resolvida por: motor da skill local"
$COALA stats                                                    # contagens coerentes com o ingest
$COALA recall "tema central do projeto" --budget 800            # devolve excertos do projeto
git check-ignore -v .agents/<p>-coala-memory-agent-skill/memory/coala.sqlite   # base ignorada (política ignore)
ls -l .agents/skills/ .claude/skills/                           # symlinks → ../(../.agents/)<skill>
```

O `doctor` do instalador cobre: convenção de nome, manifesto, ficheiros geridos (intactos/personalizados),
motor local × global, `ingest.json`, `.gitignore` e `git check-ignore`/`ls-files`, registo por symlinks,
bloco no AGENTS.md; e, pelo motor local: runtime, permissões, WAL, `quick_check`, esquema v2, FTS5
`integrity-check`, chunks↔índice, órfãos, cadeia de supersessão, ≤ 1 versão ativa por chave,
proveniência, contagens e **frescura** (ficheiros × última ingestão, por sha256).

## 6. Operação diária

É feita pela skill local (ver o `SKILL.md` gerado): `recall` no início de cada tarefa, `search`/`graph`
quando preciso, `add`/`supersede` no fim para o que for durável, `ingest` quando o material muda
(o `doctor` avisa). `--tags a,b` exige todas as tags; `--any-tags a,b` basta uma.

## 7. Atualizar

Depois de mudar o motor ou o template nesta skill global: `$INST install --project <p>` em cada projeto
(`$INST list` mostra-os). O esquema migra de forma aditiva (`PRAGMA user_version`). Motor local com
alterações próprias é preservado (WARN no doctor) até `--force`.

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

## 10. Remover (manual, reversível)

Não há comando de desinstalação — remoção é decisão humana:
1. `$COALA backup --out ~/algures/<p>-coala-final.sqlite`
2. apagar os symlinks `.agents/skills/<skill>` e `.claude/skills/<skill>` e o bloco `coala-memory` do AGENTS.md
3. mover `.agents/<skill>/` para fora do projeto (ou apagá-la, com o backup feito).

## 11. Problemas comuns

| Mensagem | Causa | Solução |
|---|---|---|
| `nenhuma memória CoALA local encontrada …` (exit 3) | projeto sem instalação, ou comando fora do projeto | `$INST install --project <raiz>` ou corre dentro do projeto |
| `há mais do que uma memória CoALA em …/.agents` (exit 2) | duas skills `*-coala-memory-agent-skill` | mantém uma; `--db` para escolher |
| `o projeto já tem uma memória CoALA própria …` | topologia própria (ex. ondokai) | não instalar; `--allow-foreign` só de propósito |
| doctor `WARN frescura` | material mudou desde a última ingestão | `$COALA ingest` |
| doctor `FAIL git ignora a base` | `.gitignore` alterado/removido | `$INST install --project <p>` repõe |
| doctor `FAIL uma versão ativa por chave` | escrita externa à base | `supersede` as versões a mais ou `restore` |
| `conflito (personalizado, preservado)` | editaste um ficheiro gerido | mantém, ou `--force` (fica `.bak`) |
