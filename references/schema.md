# Esquema CoALA-SQLite — referência técnica

Implementação: `../scripts/coala.py` (Python 3, apenas stdlib). DB: `~/.coala-memory/coala.sqlite`
(env `COALA_DB` / `--db`). `PRAGMA journal_mode=WAL`, `foreign_keys=ON`, `busy_timeout=5000`.
Permissões: diretório `0700`, ficheiro `0600`.

## DDL (idempotente — `init` pode correr N vezes)

```sql
-- Memória episódica + semântica + procedimental num registo unificado
CREATE TABLE IF NOT EXISTS memory_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  memory_type TEXT NOT NULL CHECK (memory_type IN ('episodic','semantic','procedural')),
  content TEXT NOT NULL,                -- texto do conhecimento
  origin_class TEXT NOT NULL DEFAULT 'agent'
    CHECK (origin_class IN ('owner','agent','untrusted','system')),
  supersession_key TEXT,                -- mesma chave = nova versão suplanta a antiga
  superseded_by INTEGER REFERENCES memory_entries(id),
  recorded_at TEXT NOT NULL,            -- quando gravou (bitemporal: system time)
  valid_from TEXT,                      -- quando o facto passou a valer (bitemporal: valid time)
  valid_until TEXT,                     -- NULL = ainda válido
  source TEXT,                          -- URL/caminho/conversa de origem
  tags TEXT                             -- CSV de tags
);
CREATE TABLE IF NOT EXISTS entity_nodes (
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, kind TEXT
);
CREATE TABLE IF NOT EXISTS entity_edges (
  src INTEGER REFERENCES entity_nodes(id),
  dst INTEGER REFERENCES entity_nodes(id),
  rel TEXT NOT NULL,
  UNIQUE(src,rel,dst)
);
CREATE TABLE IF NOT EXISTS chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id INTEGER REFERENCES memory_entries(id) ON DELETE CASCADE,
  text TEXT NOT NULL,
  embedding BLOB
);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text, content='chunks', content_rowid='id');
CREATE TABLE IF NOT EXISTS provenance (
  entry_id INTEGER PRIMARY KEY REFERENCES memory_entries(id),
  note TEXT
);

-- índices de apoio (acréscimos ao DDL mínimo, sem alterar a forma)
CREATE INDEX IF NOT EXISTS idx_memory_supersession ON memory_entries(supersession_key, superseded_by);
CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_entries(memory_type);
CREATE INDEX IF NOT EXISTS idx_memory_recorded ON memory_entries(recorded_at);
CREATE INDEX IF NOT EXISTS idx_chunks_entry ON chunks(entry_id);
CREATE INDEX IF NOT EXISTS idx_edges_src ON entity_edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON entity_edges(dst);
```

Tabela **opcional** (só criada se a extensão `sqlite_vec` carregar):

```sql
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0(embedding float[256]);
```

## Mapeamento CoALA → tabelas

| Memória CoALA | Onde vive | Semântica |
|---|---|---|
| Episódica | `memory_entries.memory_type='episodic'` | evento datado, ancorado em `recorded_at`/`source` |
| Semântica | `memory_type='semantic'` + `supersession_key` | facto atemporal versionado (bitemporal) |
| Procedimental | `memory_type='procedural'` | conhecimento executável (comandos, contratos, skills) |
| Working Memory | materializada por `recall` (não é tabela) | excertos orçamentados para o prompt |

Bitemporalidade: `recorded_at` = *system time* (quando a memória soube); `valid_from`/`valid_until`
= *valid time* (quando o facto vale no mundo). Um facto suplantado recebe `superseded_by` **e**
`valid_until=COALESCE(valid_until, agora)` — a versão antiga deixa de valer no momento em que é
substituída, mas o registo nunca é apagado.

## Supersessão (resolução de contradições)

- `add --key K` cria a nova versão e marca **todos** os registos ativos com `supersession_key=K`
  (`superseded_by = novo_id`, `valid_until = agora`) — nunca mais que uma versão ativa por chave.
- `supersede <id> --content "…"` faz o mesmo para um registo concreto, herdando tipo/origem/chave/tags.
- Cada evento é registado em `provenance.note` (`Suplantado por #N`, `Suplanta #M`, fonte, origem).
  `provenance.entry_id` é chave primária: notas múltiplas são concatenadas com ` | `.
- Por predefinição, `search`/`recall` **excluem** registos suplantados e expirados; `--include-superseded`
  e `--include-expired` trazem-nos de volta (marcados como `SUPERADO por #N` / `EXPIRADO`).

## Busca híbrida e fórmula RRF

Dois canais independentes, unidos por **Reciprocal Rank Fusion** (Cormack et al., 2009):

```
score(d) = Σ_m  w_m / (k + r_m(d))        k = 60
```

- `m ∈ {fts, vec}`; `r_m(d)` = posto do documento `d` no canal `m` (1-based, melhor = 1).
- `w_fts`, `w_vec` configuráveis: `--w-fts`/`--w-vec` ou env `COALA_RRF_W_FTS`/`COALA_RRF_W_VEC`
  (predefinido 1.0 cada). Ex.: `--w-fts 2 --w-vec 0.5` prioriza léxico.
- O ranking por canal é materializado em tabelas temporárias (`fts_scores`, `vec_scores`) e a fusão
  corre em SQL com **funções de janela**: `ROW_NUMBER() OVER (ORDER BY s ASC)` (FTS, BM25 mais
  baixo é melhor) e `ROW_NUMBER() OVER (ORDER BY sim DESC)` (vetor, cosseno mais alto é melhor);
  depois `SUM(w_m / (k + r))` agrupado por documento.

Canal FTS: `chunks_fts MATCH <consulta>` com tokens entre aspas unidos por `OR` (as aspas impedem
erros de sintaxe FTS5); `bm25(chunks_fts)` dá o score léxico (mais negativo = melhor). Nota: `bm25()`
só pode ser usado onde a tabela FTS está no `FROM` direto, por isso o melhor-por-entrada é calculado
fora do agregado.

Canal vetorial: similaridade de cosseno (em Python) entre o vetor da consulta e o de cada chunk;
fica o melhor chunk por entrada. Registos suplantados/expirados são filtrados **antes** da avaliação
em ambos os canais.

## Fallback vetorial determinístico (sem `sqlite_vec`)

Ordem de tentativa:

1. `import sqlite_vec` (ou `load_extension`) → usa `vec0` + `serialize_float32` para kNN.
2. Caso contrário — e **nunca** com erro — usa o fallback local documentado:

```
tokens = unigramas (peso 1.0) + bigramas consecutivos (peso 0.75)   [minúsculas, sem diacríticos]
índice = sha1(feature) primeiros 4 bytes → % 256                     [hashing trick]
vetor  = contagens pesadas por índice                                [float32 × 256]
vetor  = vetor / ‖vetor‖₂                                            [normalização L2]
semelhança = cosseno (produto interno de vetores normalizados)       [em Python]
```

É determinístico (SHA-1, sem aleatoriedade de processo), offline, sem pip e sem falhar por falta de
extensão. Limitação assumida: sendo bag-of-words com hashing, aproxima sobreposição léxico-semântica
(não captura sinonímia como um embedding neuronal). A troca por `sqlite_vec`/modelos reais é
transparente: o contrato da busca não muda.

## Chunks

Conteúdo dividido em pedaços de ≤ 1200 caracteres por fronteiras de parágrafo (mantendo frases
juntas). Cada chunk tem: texto (FTS5 via tabela de conteúdo externo) + embedding BLOB
(`struct '<256f'`).

## Estimativa de tokens e portão de saída

- Tokens ≈ `ceil(chars / 4)` (determinístico; é uma estimativa conservadora, não um tokenizer real).
- `recall` enche a working memory por seleção gulosa: ordena por relevância (0.7) + recência (0.3),
  entra quem couber no `--budget`; um excerto grande não bloqueia os seguintes.
- Toda a saída passa por **redação** de segredos (padrões `sk-`, `whsec_`, `cfut_`, `ghp_`, `AKIA…`,
  `xox*`, `hf_`, `glpat-`, `npm_`, JWT, chaves privadas, `api_key=…`) e por um **portão de 48 KB**
  (com aviso de truncagem). A redação é na saída; o conteúdo é guardado tal como foi dado.

## Regras de origem (proveniência)

| `origin_class` | Uso |
|---|---|
| `owner` | dito/determinado pelo humano — máxima confiança |
| `agent` | deduzido/gerado pelo agente |
| `untrusted` | web, terceiros, dados não validados — nunca promover sem validação |
| `system` | registos de infraestrutura/automação |

`add --source https://…` com `--origin` no predefinido (`agent`) é reclassificado automaticamente
para `untrusted`. Cada inserção escreve nota em `provenance` (origem, fonte, suplantamentos).
