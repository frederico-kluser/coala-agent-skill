---
name: coala-agent-skill
description: "Instalador e configurador da memória CoALA/SQLite LOCAL por projeto — cria e atualiza, de forma idempotente, <projeto>/.agents/<projeto>-agent-skill/ (skill local chamada durante o desenvolvimento, motor Python stdlib, schema e memory/coala.sqlite), regista-a para os agentes, valida com doctor, migra material (import/ingest) e gere backup/restauro. Use SEMPRE que o pedido for instalar, configurar, atualizar, diagnosticar, listar ou migrar memória CoALA/persistente num projeto — 'instala a memória coala aqui', 'configura memória de longo prazo neste projeto', 'doctor da memória', 'atualiza o motor coala', 'que projetos têm memória'. NÃO guarda nem recupera memórias: isso é feito pela skill local <projeto>-agent-skill de cada projeto. Não existe memória global."
license: MIT
metadata:
  maintainer: ondokai
  version: 2.0.0
  type: installer
---

# CoALA — instalador da memória LOCAL por projeto

Esta é a **única** skill CoALA global da máquina, e **não é uma memória**: é o guia e as
ferramentas que **instalam e configuram**, dentro de cada projeto, uma memória CoALA/SQLite local
(episódica, semântica, procedimental + working memory orçamentada) e a **skill local** que os agentes
chamam durante o desenvolvimento. Não existe memória global — cada projeto tem a sua.

```bash
INST="python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py"
```

Tudo em Python 3 stdlib (sem pip). Modelo e fundamentação: `references/coala.md`,
`references/base-tecnica.md` (origem declarada + rastreabilidade) e `references/fundamentacao-coala-sqlite.md`.

## O que o instalador cria em cada projeto

```
<projeto>/
├── .agents/<projeto>-agent-skill/     ← convenção obrigatória de nome
│   ├── SKILL.md            skill local (gerida): ciclo orientar→recuperar→agir→aprender
│   ├── coala.json          manifesto: versões, sha256 dos ficheiros geridos, política git
│   ├── ingest.json         fontes do material do projeto (é do utilizador; nunca reescrito)
│   ├── scripts/coala.py    motor vendorizado (cópia exata de scripts/coala.py desta skill)
│   ├── references/schema.md  DDL canónico, RRF, fallback vetorial (gerido)
│   └── memory/             0700 · coala.sqlite (0600, WAL) · .gitignore · backups/
├── .agents/skills/<skill> → ../<skill>            registo para agentes (symlink relativo)
├── .claude/skills/<skill> → ../../.agents/<skill> registo para Claude Code
└── AGENTS.md / CLAUDE.md   bloco gerido "Memória CoALA local" (só se o ficheiro existir)
```

## Quando usar

- "Instala/configura memória CoALA (persistente, de longo prazo) neste projeto" → `install`.
- "A memória do projeto está bem?", "falta ingerir algo?" → `doctor`.
- "Atualiza o motor/skill local" (depois de mudar esta skill) → `install` outra vez (idempotente).
- "Que projetos têm memória?" → `list`.
- Trazer material/registos de outra base CoALA para um projeto → `import` (motor local), ver `references/migrar.md`.

## Quando NÃO usar

- Para guardar ou recuperar conhecimento → usa a skill local do projeto
  (`<projeto>-agent-skill`); esta skill não tem memória nenhuma.
- Em projetos com memória CoALA própria noutra topologia (ex.: **ondokai**, `.agents/skills/ondokai-agent-skill`,
  motor Node — veredito "não mexer"): o instalador recusa-se (`--allow-foreign` só com decisão consciente).
- Na home ou na raiz do sistema (recusado): a memória é sempre por projeto.

## Pré-requisitos (verificados pelo instalador)

| Requisito | Estado se faltar |
|---|---|
| `python3` ≥ 3.8 | FAIL (exit 3) |
| SQLite com **FTS5** | FAIL (exit 3) |
| `sqlite-vec` (opcional) | INFO — fallback vetorial `hashing-256` determinístico |
| `pdftotext` (opcional, poppler) | INFO — regras `pdf` do ingest ficam inativas |
| `git` (opcional) | INFO — sem verificação do `.gitignore` |

## Instalar num projeto (passo a passo)

```bash
$INST install --project /caminho/do/projeto --dry-run   # 1. plano, sem escrever nada
$INST install --project /caminho/do/projeto             # 2. instala (repetir = NO-OP)
# 3. (opcional) rever .agents/<p>-agent-skill/ingest.json → reinstalar atualiza o SKILL.md
$INST install --project /caminho/do/projeto --ingest    # 4. ingere o material do projeto
$INST doctor  --project /caminho/do/projeto             # 5. verificação pós-instalação (0 FAIL)
```

Opções: `--name <p>` (nome ≠ pasta), `--git-policy ignore|track-dump`, `--agents-md auto|skip|create`,
`--no-register`, `--force` (substitui ficheiros geridos personalizados, guardando `.bak`),
`--allow-foreign`. Guia completo, `ingest.json` e verificação: `references/instalar.md`.

## Depois de instalado — a skill local

Os agentes usam a skill local (descoberta pelos symlinks e pelo bloco no AGENTS.md):

```bash
COALA="python3 .agents/<projeto>-agent-skill/scripts/coala.py"
$COALA recall "<tarefa>" --budget 1500          # orientar (início de cada tarefa)
$COALA search "<termos>" --limit 5              # recuperar (--tags = todas · --any-tags = basta uma)
$COALA add --type semantic --content "…" --key "<assunto>"   # aprender (fim da tarefa)
$COALA ingest · doctor · backup · stats · where · export --format jsonl
$COALA import --jsonl <f|-> [--dry-run]         # refaz registos/supersessões pelos ids por conteúdo
$COALA forget --tag <t> --dry-run               # conta; sem --dry-run APAGA de verdade (privacidade)
```

O motor resolve a base sozinho (motor vendorizado → a sua `memory/`; ou descoberta a subir do
diretório atual) e **nunca** cai numa base global: sem instalação dá `Erro … — Solução: instala …` (exit 3).

## Atualizar, migrar, backup

- **Atualizar** depois de mudar esta skill: `$INST install --project <p>` — só reescreve ficheiros
  geridos cujo sha256 bate com o manifesto (personalizados ficam, com aviso); `doctor` mostra drift.
- **Migrar** registos de outra base CoALA: `$COALA import --from <base> --key-prefix … | --ids … | --tags …`
  (origem só-leitura; preserva `recorded_at`, proveniência e cadeias de supersessão; idempotente).
  Entre máquinas/bases sem acesso ao ficheiro: `export --format jsonl --out f` → `import --jsonl f`
  (esquema v3: ids por conteúdo, iguais em qualquer máquina; reimportar = 0 registos novos).
- **Esquecer** (privacidade): `$COALA forget --tag <t> [--dry-run]` apaga todas as versões com a tag em
  todas as tabelas (FTS5, vetores, proveniência, grafo); irreversível — conta antes com `--dry-run`.
- **Backup/restauro**: `$COALA backup` (snapshot consistente em `memory/backups/`) e
  `$COALA restore --from <f> --yes` (faz backup da base atual antes).
- **Listar**: `$INST list [--root ~/Projects]` (também sinaliza topologias próprias, ex. ondokai).

## Política git

Predefinido `ignore`: `memory/` fica fora do git (`memory/.gitignore` = `*` + `!.gitignore`) — a base
é binária, local e pode ter detalhes de infraestrutura; versiona-se a skill (SKILL.md, scripts/,
references/, ingest.json, coala.json). `track-dump`: a base continua fora, mas versiona-se
`memory/coala.canonical.jsonl` (dump determinístico, segredos mascarados) para diff humano.
O `doctor` falha se o git não estiver a ignorar a base ou se ela estiver no índice.

## Regras de ouro (valem para todas as instalações)

1. **Uma memória por projeto**, sempre em `.agents/<projeto>-agent-skill/`. Sem memória global.
2. **Proveniência primeiro**: `owner` > `agent` > `untrusted` (web, PDFs de terceiros); `system` = automação.
   `untrusted` nunca vira diretiva sem validação humana.
3. **Supersessão, nunca reescrita**: factos mudam por chave; material que some expira; nada se apaga
   (exceto o `forget --tag` explícito, para privacidade).
4. **Recall orçamentado, nunca dump**; saída mascarada de segredos; **nunca guardar segredos**.
5. **Idempotência total**: reinstalar, reingerir e reimportar sem mudanças é NO-OP.
6. **Nada destrutivo sem rede**: `--force` guarda `.bak`; `restore` faz backup antes; backups nunca sobrescrevem.

## Contrato de erros

`Erro: <o quê> — Solução: <o que fazer>` em stderr · exit `0` sucesso · `1` operacional (inclui
doctor com FAIL) · `2` uso inválido · `3` dependência/instalação em falta. Saída limitada a 48 KB.

## Testes

```bash
python3 ~/Agent-Skills/coala-agent-skill/scripts/coala.py --selftest          # motor: 58 testes offline
python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py --selftest  # instalador: 19 testes offline
```

## Referências

- `references/instalar.md` — guia completo: instalação, `ingest.json`, verificação pós-instalação, atualização, remoção.
- `references/migrar.md` — fusão das duas skills antigas, aposentação da memória global e destino verificado dos 4791 registos.
- `references/consolidacao-memoria-20260927.md` — consolidação da memória interna da máquina em CoALA: 81 `LEARNINGS.md` migrados, todas as skills de memória deletadas, 34 memórias locais, regras novas (aprender = `coala.py add`).
- `references/consolidacao-conhecimento-20260927.md` — etapa 2: as 10 skills `knowledge-*` da suite ComfyUI migradas para a memória CoALA do projeto (registos `#317–#326`, chaves `knowledge/<skill>`) e deletadas; 23 ficheiros vivos repontados; conhecimento vive só no CoALA.
- `references/template.md` — anatomia da skill por projeto (derivada da implementação ondokai, traduzida para Python stdlib).
- `references/schema.md` — DDL canónico v3, id por conteúdo, resolução da base, ingestão, importação (`--from`/`--jsonl`), `forget`, RRF, fallback vetorial.
- `references/coala.md` — modelo CoALA, porque a memória é local, Letta/MemGPT, OpenClaw, LANTERN.
- `references/base-tecnica.md` + `references/fundamentacao-coala-sqlite.md` — base técnica (origem declarada).
- `scripts/link-skill-global.sh` / `scripts/unlink-skill-global.sh` — registar/desregistar skills nos 12 skill roots.
