# Consolidação do conhecimento em CoALA — 2026-09-27 (etapa 2)

Decreto executado: **"configure o coala do começo ao fim nesse projeto e delete todas as skills de
conhecimento para ficar apenas no coala"**. A etapa 1 (CoALA do começo ao fim em `t-8000`) estava
concluída e foi confirmada por `doctor` (1197 registos · SAUDÁVEL · 0 falhas); este documento cobre a
**etapa 2**: apagar as skills de conhecimento, com o conhecimento a viver **apenas** no CoALA.

## Estado final (a uma linha)

**Conhecimento de domínio só no CoALA.** As 10 skills `knowledge-*` da suite ComfyUI foram migradas
para a memória CoALA local do `comfyui-agent-skill` (10 registos `semantic`, chaves `knowledge/<skill>`)
e **deletadas** (diretórios + symlinks); as 7 skills `task-*` (procedimento) ficam e estão repontadas
para o CoALA; 23 ficheiros vivos repontados; doctor 0 falhas · 0 avisos.

## 1. Migração (skills → memória CoALA do comfyui-agent-skill)

Um registo `semantic` por skill — conteúdo integral (SKILL.md + docs de referência + scripts), sem
`LEARNINGS.md` (já migrado na etapa anterior, chave `learnings/<skill>`):

| Skill deletada | Registo | Chave | Conteúdo |
|---|---|---|---|
| `knowledge-comfyui-api` | #317 | `knowledge/knowledge-comfyui-api` | 3 ficheiros · 4.9 KB |
| `knowledge-comfyui-api-nodes` | #318 | `knowledge/knowledge-comfyui-api-nodes` | 11 ficheiros · 20.6 KB |
| `knowledge-comfyui-workflows` | #319 | `knowledge/knowledge-comfyui-workflows` | 9 ficheiros · 9.3 KB |
| `knowledge-image-editing` | #320 | `knowledge/knowledge-image-editing` | 7 ficheiros · 8.4 KB |
| `knowledge-image-enhance` | #321 | `knowledge/knowledge-image-enhance` | 6 ficheiros · 6.1 KB |
| `knowledge-image-masking` | #322 | `knowledge/knowledge-image-masking` | 5 ficheiros · 5.5 KB |
| `knowledge-runpod-infra` | #323 | `knowledge/knowledge-runpod-infra` | 5 ficheiros · 6.2 KB |
| `knowledge-runpod-provisioning` | #324 | `knowledge/knowledge-runpod-provisioning` | 6 ficheiros · 14.2 KB |
| `knowledge-scail2` | #325 | `knowledge/knowledge-scail2` | 6 ficheiros · 7.6 KB |
| `knowledge-scail2-native` | #326 | `knowledge/knowledge-scail2-native` | 4 ficheiros · 6.7 KB |

Proveniência `agent`, tags `knowledge,conhecimento,comfyui,<skill>`, fonte `.agents/skills/<skill>`.
Recuperação: `coala.py search "<termos>" --tags <skill>` (10/10 verificado).

## 2. Deleção (10 diretórios + 10 symlinks)

- Diretórios em `Agent-Skills/comfyui-agent-skill/.agents/skills/` (fonte única; `.claude/skills` é symlink).
- Symlinks em `~/.agents/skills/` — **única** skill root com registos `knowledge-*` (verificado em
  `~/.claude`, `~/.jcode`, `~/.pi/agent`, `~/.dsh`, `~/.codex`).
- **`provisioning.sh` preservado**: `knowledge-runpod-provisioning/scripts/` →
  `task-launch-runpod-pod/scripts/provisioning.sh` (é ferramenta procedural usada pelas `task-*`;
  o conteúdo também está no registo #324 e no backup).

## 3. Salvaguarda (antes de qualquer deleção)

`~/Agent-Skills/_backup-pre-remocao-knowledge-skills-20260927-073831.tar.zst` (0600 · 132 entradas):
os 10 diretórios completos, os 10 symlinks e todos os ficheiros editados (catalog.md, project-router,
7 task-*/SKILL.md, README/AGENTS/CLAUDE.md, docs/image-editing.md, 8 docs de bundles).
Reverter: `tar --zstd -xpf <backup> -C ~` (+ git: as edições são working tree por commitar).

## 4. Centralização (23 ficheiros vivos repontados)

- **`catalog.md`**: secção "Conhecimento" virou tabela de **chaves CoALA** (com legenda: `knowledge-*`
  designa chave `knowledge/<skill>`, não skill); cadeias típicas marcadas `CoALA knowledge-*`.
- **`project-router/SKILL.md`**: protocolo e cadeias passam a carregar conhecimento via
  `coala.py search/recall`; regras repontadas.
- **7 `task-*/SKILL.md`**: `description` + corpo — referências a knowledge skills → registos CoALA;
  instruções residuais `Append em LEARNINGS.md` → `coala.py add --type episodic` (regra vigente).
- **`README.md`/`AGENTS.md`/`CLAUDE.md`** do repo: caminho do `provisioning.sh`, pointers de
  conhecimento e as passagens **obsoletas** de `meta-*`/`LEARNINGS.md` (herdadas da etapa anterior)
  corrigidas para o modelo CoALA.
- **`docs/image-editing.md`** + **8 docs de bundles** (`workflows-api/*/README.md`, `API_REFERENCE_*.md`):
  `.agents/skills/knowledge-X` → registo CoALA `knowledge-X`.
- **Notação**: `CoALA knowledge-X` / "chave `knowledge/knowledge-X`" = registo na memória CoALA local.
  Históricos (`LEARNINGS.md` das skills sobreviventes, docs desta skill) intocados — por decisão.

## 5. Verificações

- **Recuperação**: 10/10 chaves devolvidas por `search --tags <skill>` (registos #317–#326).
- **Referências mortas**: 0 — todo o `knowledge-` restante em documentos vivos é chave CoALA
  (tabela do catálogo) ou nota histórica ("antes em …"); nenhum ponto a skill deletada como skill.
- **Varredura**: nenhum diretório `knowledge-*` restante na suite ComfyUI; catálogo de skills das
  sessões deixa de as listar.
- **`doctor`** (comfyui): `SAUDÁVEL · 0 falha(s) · 0 aviso(s)` após `ingest` do material editado
  (17 segmentos atualizados — contratos AGENTS/CLAUDE/README + docs).
- **`doctor`** (t-8000): inalterado, SAUDÁVEL.

## 6. Reverter

Tudo está no backup (`tar --zstd -xpf <bk> -C ~`) e no git de cada repo. Os registos CoALA criados
ficam na base (nada se apaga); se a migração for refeita, `add` com a mesma chave suplanta (NO-OP
semântico).

## 7. Extensão aprovada — skills `knowledge-*` locais de outros projetos (mesmo dia)

O operador confirmou estender o decreto: as **13 skills `knowledge-*` locais** de 3 projetos foram
migradas para o CoALA do **próprio projeto** e deletadas, com o mesmo padrão:

| Projeto | Skills deletadas | Registos CoALA |
|---|---|---|
| `website` | `knowledge-architecture`, `knowledge-code-style` | #396–#397 (chaves `knowledge/<skill>`) |
| `presentation-generator` | `knowledge-architecture`, `knowledge-code-conventions`, `knowledge-component-api-reference`, `knowledge-design-tokens`, `knowledge-effects-and-reveal`, `knowledge-presentation-generator`, `knowledge-slide-template-catalog` | #43–#49 |
| `model-selector-ink` | `knowledge-architecture`, `knowledge-code-style`, `knowledge-data-pipeline`, `knowledge-table-ui` | #69–#72 |

- **Conteúdo integral** (SKILL.md + `references/`), sem `LEARNINGS.md` (já migrado na etapa anterior).
- **Backup**: `~/Agent-Skills/_backup-pre-remocao-knowledge-skills-locais-20260927-080126.tar.zst`
  (0600 · 132 entradas) — os 13 diretórios + todos os ficheiros editados dos 3 projetos.
- **Repointados**: os 3 `catalog.md` (secções Knowledge → registos CoALA + legenda; secções "Meta"
  com links quebrados da consolidação anterior corrigidas), `project-router/SKILL.md` de cada projeto,
  6 `task-*/SKILL.md`/skills de domínio (wiki-links `[[knowledge-X]]` → `CoALA knowledge-X`),
  `AGENTS.md`/`CLAUDE.md` do `presentation-generator` (CLAUDE.md é symlink).
- **Verificações**: 13/13 chaves recuperáveis (`search --tags <skill>`) · 0 referências mortas em
  documentos vivos · `doctor` SAUDÁVEL (0 falhas · 0 avisos) nos 3 projetos · nenhum `knowledge-*`
  restante em `~/Projects` ou `~/Agent-Skills`.
- **Históricos intocados** (por decisão, como na etapa anterior): `LEARNINGS.md` das skills
  sobreviventes e os relatórios de bootstrap/análise (`.agents/_bootstrap|bootstrap|docs/*`) — são
  snapshots de um momento, não instruções vivas.

## 8. Fronteira (em aberto)

- Nenhuma pendência de âmbito: as duas etapas do decreto estão executadas e verificadas. As memórias
  `ondokai` (topologia própria, "não mexer") não foram tocadas.