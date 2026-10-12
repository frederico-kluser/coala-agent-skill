# Base técnica do CoALA — origem e rastreabilidade

> **Nota (v3, 2026-10-12):** este documento regista a base técnica ORIGINAL (2026-09-26) e a
> rastreabilidade das decisões das v1–2. Três linhas da tabela já não descrevem o motor: a fusão RRF,
> o tríptico com `sqlite-vec` e o fallback hashing-256 saíram na v3, depois de medidos. O que mudou e
> porquê — com a pesquisa e as medições — está em `pesquisa-2026-10.md`; o esquema atual, em `schema.md`.

Este documento cumpre o bloco `<base_tecnica_coala>` do prompt
`/home/ondokai/Documentos/prompt-coala-skill-unica-instaladora.xml`: declara **de onde vem** a
documentação técnica e liga cada decisão do motor/instalador à passagem que a fundamenta.

## De onde vem esta documentação técnica

| Campo | Valor |
|---|---|
| **ORIGEM (de onde é)** | Material de investigação fornecido pelo operador: "Arquitetura CoALA e Persistência Local com SQLite: Fundamentação Académica e Práticas de Gestão de Contexto em Agentes de Longo Horizonte" |
| **FICHEIRO/URL de origem** | Texto colado pelo operador na sessão de 2026-09-26 como "material original" do prompt `coala-skill-unica-instaladora`; cópia convertida em `references/fundamentacao-coala-sqlite.md` (antes em `coala-memoria-material/references/`) |
| **VERSÃO / DATA do material** | 2026-09-26 · ficheiro `fundamentacao-coala-sqlite.md` com sha256 `050e6b80c037ee9b2abf890b3c7ee815a7a85536b550d9c5230bec3eb321617f` (mantido byte a byte) |
| **FORNECIDO POR (quem/onde)** | Operador da máquina (ondokai), na conversa com o agente; proveniência `owner` |
| **OBSERVAÇÕES (escopo, avisos)** | Na conversão removeram-se marcadores `[cite: …]` sem referência resolvível e normalizou-se o diagrama do espaço de ações, que vinha corrompido. Fontes primárias citadas no material: Sumers et al. (CoALA, arXiv:2309.02427), Packer et al. (MemGPT/Letta), Steinberger (OpenClaw), Subramani (LANTERN, 2026), Cormack et al. (RRF, 2009). As afirmações quantitativas do material (ex.: "< 25 ms", "até 1.000.000 de registos") são do material, não medições desta máquina. |

Verificação de integridade: segmentar `fundamentacao-coala-sqlite.md` com o segmentador markdown do
motor reproduz **exatamente** os 59 registos `acervo/coala-memoria-material/…` da antiga memória
global (verificado em 2026-09-26). Os 59 registos estão também no arquivo da base global (ver `migrar.md`).

## Rastreabilidade: fundamentação → implementação

| Secção da fundamentação | Decisão materializada | Onde |
|---|---|---|
| Taxonomia quádrupla (working / episódica / semântica / procedimental) | `memory_type ∈ {episodic, semantic, procedural}` + working memory = `recall` orçamentado | `schema.md` (DDL, mapeamento), `coala.py cmd_recall` |
| Espaço de ações internas (Retrieval / Reasoning / Learning) | ciclo da skill local: orientar (`recall`) → recuperar (`search`, `graph`) → agir → aprender (`add`, `supersede`, `ingest`) | template `SKILL.md.tmpl` |
| Context cliff (LANTERN): compactação apaga factos | nunca injetar tudo; recall por orçamento de tokens; factos persistem fora da janela | `budgeted_selection`, regra da janela de contexto |
| SQLite local-first, WAL, monolítico, zero-ops | um ficheiro `memory/coala.sqlite` por projeto, WAL, `busy_timeout`, sem servidor | `connect_path`, instalador |
| Tríptico FTS5 + sqlite-vec + CTEs | `chunks_fts` (BM25), `chunks_vec` opcional, grafo por CTE recursiva | `fts_search`, `init_schema`, `cmd_graph` |
| RRF `Σ w_m/(k + r_m)`, k = 60, via funções de janela | fusão em SQL com `ROW_NUMBER() OVER` e pesos `--w-fts/--w-vec` | `hybrid_search` |
| OpenClaw: contingência se sqlite-vec falhar | fallback determinístico hashing-256 (sha1, L2), nunca falha | `embed_text`, `init_schema` |
| OpenClaw: `origin_class` owner/agent/untrusted/system + barreira | CHECK na coluna; web → `untrusted` automático; `untrusted` nunca vira diretiva | `cmd_add`, regras de ouro |
| Supersession key (resolver contradições sem reprocessar) | `supersession_key` + `superseded_by`; ≤ 1 versão ativa por chave (verificado no `doctor`) | `insert_entry`, `doctor_report` |
| Bitemporalidade (data do facto ≠ data de gravação) | `recorded_at` (system time) + `valid_from`/`valid_until` (valid time); expiração em vez de apagar | `supersede_entry`, `expire_entry` |
| Envenenamento por injeção indireta | material de terceiros (PDFs/web) entra `untrusted`; saída mascarada; nada de segredos | `ingest.json` (`origin`), `redact` |
| Sobrecarga de deliberação contínua (escrita por LLM é cara) | ingestão extrativa e determinística (zero chamadas LLM), idempotente | `run_ingest` |
| OpenClaw file-first / sem estado oculto | a skill local é ficheiros legíveis (SKILL.md, ingest.json, coala.json); dump canónico JSONL para diff | instalador, `export --format jsonl` |
| OpenClaw: concorrência otimista (hash antes de reescrever) | o instalador só reescreve ficheiros geridos cujo sha256 bate com o manifesto; personalizados são preservados (`--force` guarda `.bak`) | `coala-install.py cmd_install` |

## Limites assumidos

- O fallback vetorial não captura sinonímia; o contrato permite trocar por `sqlite-vec` + embeddings reais.
- A ingestão não interpreta o material (não resume nem extrai factos com LLM): segmenta e indexa.
  Factos derivados entram pelo agente com `add` (origem `agent`) ou pelo operador (`owner`).
