#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
coala.py — Motor de memória persistente CoALA sobre SQLite (apenas stdlib).

Arquitetura (Sumers et al., "Cognitive Architectures for Language Agents"):
  - Memória Episódica    -> registos cronológicos ancorados no tempo
  - Memória Semântica    -> factos atemporais com proveniência e supersessão
  - Memória Procedimental-> conhecimento executável (skills, comandos, contratos)
  - Working Memory       -> `recall` materializa excertos orçamentados p/ prompt

Base de dados: ~/.coala-memory/coala.sqlite  (override: env COALA_DB ou --db)
Modo WAL ativo. FTS5 (BM25) para ranking léxico + vetores para ranking semântico,
fusão Reciprocal Rank Fusion (RRF) executada em SQL com funções de janela.

Uso:  python3 scripts/coala.py <comando> [opções]   |   python3 scripts/coala.py --selftest
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import struct
import sys
import tempfile
from datetime import datetime, timezone

# ----------------------------------------------------------------- constantes
RRF_K = 60                       # constante k da fórmula RRF (Cormack et al., 2009)
EMBED_DIMS = 256                 # dimensões do vetor (fallback hashing)
CHUNK_MAX_CHARS = 1200           # tamanho máximo de um chunk
TOKEN_CHARS = 4                  # estimativa: 1 token ≈ 4 caracteres
MAX_OUTPUT_BYTES = 48 * 1024     # portão de saída: 48 KB
DEFAULT_BUDGET = 2000            # orçamento padrão do recall (tokens estimados)

DB_ENV = "COALA_DB"
W_FTS_ENV = "COALA_RRF_W_FTS"
W_VEC_ENV = "COALA_RRF_W_VEC"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS memory_entries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  memory_type TEXT NOT NULL CHECK (memory_type IN ('episodic','semantic','procedural')),
  content TEXT NOT NULL,
  origin_class TEXT NOT NULL DEFAULT 'agent'
    CHECK (origin_class IN ('owner','agent','untrusted','system')),
  supersession_key TEXT,
  superseded_by INTEGER REFERENCES memory_entries(id),
  recorded_at TEXT NOT NULL,
  valid_from TEXT,
  valid_until TEXT,
  source TEXT,
  tags TEXT
);
CREATE TABLE IF NOT EXISTS entity_nodes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT UNIQUE NOT NULL,
  kind TEXT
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
CREATE INDEX IF NOT EXISTS idx_memory_supersession ON memory_entries(supersession_key, superseded_by);
CREATE INDEX IF NOT EXISTS idx_memory_type ON memory_entries(memory_type);
CREATE INDEX IF NOT EXISTS idx_memory_recorded ON memory_entries(recorded_at);
CREATE INDEX IF NOT EXISTS idx_chunks_entry ON chunks(entry_id);
CREATE INDEX IF NOT EXISTS idx_edges_src ON entity_edges(src);
CREATE INDEX IF NOT EXISTS idx_edges_dst ON entity_edges(dst);
"""

VEC_EXT_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_vec USING vec0(embedding float[256]);
"""

# ------------------------------------------------------------- contrato erros
class CoalaError(Exception):
    """Erro com contrato estável: 'Erro: <o quê> — Solução: <o que fazer>'."""
    exit_code = 1
    label = "Erro"

    def __init__(self, what: str, solution: str):
        super().__init__(f"{self.label}: {what} — Solução: {solution}")
        self.what = what
        self.solution = solution

    def render(self) -> str:
        return f"{self.label}: {self.what} — Solução: {self.solution}"


class UsageError(CoalaError):
    exit_code = 2
    label = "Erro"


class DependencyError(CoalaError):
    exit_code = 3
    label = "Erro"


# ------------------------------------------------------------------- utilitários
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def est_tokens(text: str) -> int:
    """Estimativa determinística de tokens: ceil(chars / 4), mínimo 1."""
    if not text:
        return 0
    return max(1, (len(text) + TOKEN_CHARS - 1) // TOKEN_CHARS)


def tokenize(text: str) -> list:
    return re.findall(r"[0-9A-Za-zÀ-ÿ_]+", (text or "").lower())


def chunk_text(text: str, max_chars: int = CHUNK_MAX_CHARS) -> list:
    """Divide o conteúdo em chunks por parágrafos, respeitando max_chars."""
    text = (text or "").strip()
    if not text:
        return []
    chunks = []
    current = ""
    for para in re.split(r"\n\s*\n", text):
        para = para.strip()
        if not para:
            continue
        while len(para) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(para[:max_chars])
            para = para[max_chars:].strip()
        if not para:
            continue
        if current and len(current) + len(para) + 2 > max_chars:
            chunks.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        chunks.append(current)
    return chunks or [text[:max_chars]]


# --------------------------------------------------- embeddings (fallback local)
def embed_text(text: str, dims: int = EMBED_DIMS) -> list:
    """
    Fallback determinístico SEM dependências externas (documentado em schema.md):
    hashing de unigramas (peso 1.0) + bigramas (peso 0.75) -> vetor float32 de
    `dims` dimensões, normalizado em L2. A semelhança de cosseno em Python
    aproxima sobreposição semântico-léxica; nunca falha por falta da extensão.
    """
    vec = [0.0] * dims
    toks = tokenize(text)
    feats = [(t, 1.0) for t in toks]
    feats += [(f"{a} {b}", 0.75) for a, b in zip(toks, toks[1:])]
    for feat, weight in feats:
        digest = hashlib.sha1(feat.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dims
        vec[idx] += weight
    norm = sum(v * v for v in vec) ** 0.5
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


def pack_vec(vec: list) -> bytes:
    return struct.pack(f"<{len(vec)}f", *vec)


def unpack_vec(blob: bytes) -> list:
    n = len(blob) // 4
    return list(struct.unpack(f"<{n}f", blob[: n * 4]))


def cosine(a: list, b: list) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


# ------------------------------------------------------------- redação segredos
SECRET_PATTERNS = [
    (re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}"), "sk-[REDACTADO]"),
    (re.compile(r"\bwhsec_[A-Za-z0-9_\-]{6,}"), "whsec_[REDACTADO]"),
    (re.compile(r"\bcfut_[A-Za-z0-9_\-]{6,}"), "cfut_[REDACTADO]"),
    (re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}"), "gh*_[REDACTADO]"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"), "github_pat_[REDACTADO]"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "AKIA[REDACTADO]"),
    (re.compile(r"\bxox[baprs]-[A-Za-z0-9\-]{10,}"), "xox*-[REDACTADO]"),
    (re.compile(r"\bhf_[A-Za-z0-9]{20,}"), "hf_[REDACTADO]"),
    (re.compile(r"\bglpat-[A-Za-z0-9_\-]{16,}"), "glpat-[REDACTADO]"),
    (re.compile(r"\bnpm_[A-Za-z0-9]{30,}"), "npm_[REDACTADO]"),
    (re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"), "jwt-[REDACTADO]"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"),
     "[CHAVE-PRIVADA-REMOVIDA]"),
    (re.compile(r"(?i)\b(api[_-]?key|apikey|access[_-]?token|auth[_-]?token|token|secret|"
                r"client[_-]?secret|password|passwd)"
                r"(\s*[=:]\s*)[\"']?[A-Za-z0-9_\-/+\.]{12,}[\"']?"),
     lambda m: f"{m.group(1)}{m.group(2)}[REDACTADO]"),
]


def redact(text: str) -> str:
    """Mascara valores com aspeto de segredo. Aplica-se a TODA a saída."""
    if not text:
        return text
    for pattern, repl in SECRET_PATTERNS:
        text = pattern.sub(repl, text)
    return text


def emit(text: str) -> None:
    """Escreve no stdout aplicando redação e o portão de 48 KB."""
    data = redact(text)
    if not data.endswith("\n"):
        data += "\n"
    raw = data.encode("utf-8")
    if len(raw) > MAX_OUTPUT_BYTES:
        head = raw[: MAX_OUTPUT_BYTES - 256].decode("utf-8", errors="ignore")
        data = (head
                + "\n\n… [TRUNCADO: saída excedeu 48 KB — restringe com --type/--tags/--limit"
                  " ou usa `search`/`recall` com consultas mais específicas]\n")
    sys.stdout.write(data)
    sys.stdout.flush()


# -------------------------------------------------------------------- base dados
def db_path(override: str = None) -> str:
    if override:
        return os.path.abspath(os.path.expanduser(override))
    env = os.environ.get(DB_ENV)
    if env:
        return os.path.abspath(os.path.expanduser(env))
    return os.path.join(os.path.expanduser("~"), ".coala-memory", "coala.sqlite")


def init_schema(conn: sqlite3.Connection) -> str:
    """Cria o esquema (idempotente). Devolve o nome do backend vetorial."""
    try:
        conn.executescript(SCHEMA_SQL)
    except sqlite3.OperationalError as exc:
        if "fts5" in str(exc).lower() or "no such module" in str(exc).lower():
            raise DependencyError(
                f"o SQLite desta máquina não tem FTS5 ({exc})",
                "instala um SQLite compilado com FTS5 (padrão no Python ≥3.9 do sistema) "
                "ou define COALA_DB numa instalação alternativa")
        raise CoalaError(f"falha ao criar o esquema ({exc})", "verifica permissões do ficheiro DB")

    backend = "hashing-256"
    try:  # extensão opcional sqlite-vec; nunca falhar por falta dela
        import sqlite_vec  # type: ignore
        if hasattr(conn, "enable_load_extension"):
            conn.enable_load_extension(True)
        try:
            sqlite_vec.load(conn)  # type: ignore[attr-defined]
        except Exception:
            conn.load_extension("vec0")
        conn.enable_load_extension(False)
        conn.executescript(VEC_EXT_SQL)
        backend = "sqlite-vec"
    except Exception:
        backend = "hashing-256"
    return backend


def connect(override: str = None):
    """Abre a DB (WAL) e garante o esquema. Devolve (conn, path, backend)."""
    path = db_path(override)
    parent = os.path.dirname(path)
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, mode=0o700, exist_ok=True)
    try:
        conn = sqlite3.connect(path)
    except sqlite3.Error as exc:
        raise CoalaError(
            f"não foi possível abrir a base de dados em {path} ({exc})",
            "verifica permissões do diretório ou define COALA_DB para outro caminho")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    backend = init_schema(conn)
    return conn, path, backend


# --------------------------------------------------------------- proveniência
def add_provenance(conn, entry_id: int, note: str) -> None:
    row = conn.execute("SELECT note FROM provenance WHERE entry_id=?", (entry_id,)).fetchone()
    if row and row["note"]:
        conn.execute("UPDATE provenance SET note=? WHERE entry_id=?",
                     (row["note"] + " | " + note, entry_id))
    else:
        conn.execute("INSERT INTO provenance(entry_id, note) VALUES (?,?)", (entry_id, note))


def supersede_entry(conn, old_id: int, new_id: int, ts: str) -> bool:
    """Marca `old_id` como suplantado por `new_id`. Devolve True se fez efeito."""
    row = conn.execute("SELECT superseded_by FROM memory_entries WHERE id=?", (old_id,)).fetchone()
    if row is None or row["superseded_by"] is not None:
        return False
    conn.execute(
        "UPDATE memory_entries SET superseded_by=?, valid_until=COALESCE(valid_until, ?) WHERE id=?",
        (new_id, ts, old_id))
    add_provenance(conn, old_id, f"Suplantado por #{new_id} em {ts}")
    add_provenance(conn, new_id, f"Suplanta #{old_id}")
    return True


def index_content(conn, backend: str, entry_id: int, content: str) -> int:
    n = 0
    for ch in chunk_text(content):
        vec = embed_text(ch)
        cur = conn.execute("INSERT INTO chunks(entry_id, text, embedding) VALUES (?,?,?)",
                           (entry_id, ch, pack_vec(vec)))
        conn.execute("INSERT INTO chunks_fts(rowid, text) VALUES (?,?)", (cur.lastrowid, ch))
        if backend == "sqlite-vec":
            try:
                import sqlite_vec  # type: ignore
                conn.execute("INSERT INTO chunks_vec(rowid, embedding) VALUES (?,?)",
                             (cur.lastrowid, sqlite_vec.serialize_float32(vec)))
            except Exception:
                pass
        n += 1
    return n


def insert_entry(conn, backend: str, memory_type: str, content: str, origin: str,
                 key: str = None, source: str = None, tags: str = None,
                 valid_from: str = None, valid_until: str = None):
    """
    Insere um registo + chunks/FTS/vetores + proveniência. Se `key` (chave de
    supersessão) coincidir com registos ativos anteriores, cada um é suplantado
    por este (superseded_by + valid_until + nota de proveniência).
    Devolve (entry_id, [ids suplantados]).
    """
    ts = now_iso()
    cur = conn.execute(
        "INSERT INTO memory_entries(memory_type, content, origin_class, supersession_key,"
        " recorded_at, valid_from, valid_until, source, tags)"
        " VALUES (?,?,?,?,?,?,?,?,?)",
        (memory_type, content, origin, key, ts, valid_from, valid_until, source, tags))
    entry_id = cur.lastrowid
    index_content(conn, backend, entry_id, content)
    add_provenance(conn, entry_id,
                   f"Registado em {ts}; origem={origin}; fonte={source or 'n/a'}")
    superseded = []
    if key:
        for old_id in active_key_conflicts(conn, key, exclude_id=entry_id):
            if supersede_entry(conn, old_id, entry_id, ts):
                superseded.append(old_id)
    return entry_id, superseded


def active_key_conflicts(conn, key: str, exclude_id: int = None) -> list:
    sql = ("SELECT id FROM memory_entries WHERE supersession_key=? AND superseded_by IS NULL")
    params = [key]
    if exclude_id is not None:
        sql += " AND id != ?"
        params.append(exclude_id)
    return [r["id"] for r in conn.execute(sql, params).fetchall()]


def ensure_entities(conn, names: list, kind: str = "conceito") -> list:
    ids = []
    for name in names:
        name = name.strip()
        if not name:
            continue
        row = conn.execute("SELECT id FROM entity_nodes WHERE name=?", (name,)).fetchone()
        if row:
            ids.append(row["id"])
        else:
            cur = conn.execute("INSERT INTO entity_nodes(name, kind) VALUES (?,?)", (name, kind))
            ids.append(cur.lastrowid)
    return ids


def link_entities(conn, src_id: int, dst_id: int, rel: str) -> bool:
    try:
        conn.execute("INSERT INTO entity_edges(src, dst, rel) VALUES (?,?,?)",
                     (src_id, dst_id, rel))
        return True
    except sqlite3.IntegrityError:
        return False


# ------------------------------------------------------------------ filtros/busca
def build_filter(mtype: str = None, tags: list = None, include_superseded: bool = False,
                 include_expired: bool = False, now: str = None):
    conds = []
    params = []
    if not include_superseded:
        conds.append("e.superseded_by IS NULL")
    if not include_expired:
        conds.append("(e.valid_until IS NULL OR e.valid_until > ?)")
        params.append(now or now_iso())
    if mtype:
        conds.append("e.memory_type = ?")
        params.append(mtype)
    for tag in (tags or []):
        conds.append("(',' || LOWER(COALESCE(e.tags,'')) || ',') LIKE ?")
        params.append(f"%,{tag.strip().lower()},%")
    where = (" AND " + " AND ".join(conds)) if conds else ""
    return where, params


def build_fts_query(qtext: str) -> str:
    toks = tokenize(qtext)
    if not toks:
        raise UsageError(f"a consulta {qtext!r} não tem termos pesquisáveis",
                         "usa palavras com letras ou números (ex.: `search \"deploy cloudflare\"`)")
    return " OR ".join('"' + t.replace('"', '""') + '"' for t in toks)


def fts_search(conn, qtext: str, where: str, params: list, limit: int = 100) -> list:
    """
    Ranking léxico BM25 (mais baixo = melhor). Devolve [(eid, bm25)].
    Nota: bm25() só pode ser usado onde o FTS5 está no FROM direto, por isso a
    agregação por entrada (melhor chunk) é feita fora do SQL.
    """
    match = build_fts_query(qtext)
    sql = ("SELECT c.entry_id AS eid, bm25(chunks_fts) AS s"
           " FROM chunks_fts"
           " JOIN chunks c ON c.id = chunks_fts.rowid"
           " JOIN memory_entries e ON e.id = c.entry_id"
           " WHERE chunks_fts MATCH ? " + where +
           " ORDER BY s ASC LIMIT ?")
    try:
        rows = conn.execute(sql, [match] + list(params) + [max(limit * 4, 200)]).fetchall()
    except sqlite3.OperationalError as exc:
        raise CoalaError(f"consulta FTS5 inválida ({exc})", "simplifica a consulta (palavras soltas)")
    best = {}
    for r in rows:
        eid, s = r["eid"], r["s"]
        if eid not in best or s < best[eid]:
            best[eid] = s
    return sorted(best.items(), key=lambda kv: (kv[1], kv[0]))[:limit]


def vector_search(conn, qtext: str, where: str, params: list, limit: int = 100) -> list:
    """Ranking vetorial por cosseno (maior = melhor). Devolve [(eid, sim)]."""
    qvec = embed_text(qtext)
    sql = ("SELECT c.entry_id AS eid, c.embedding AS emb FROM chunks c"
           " JOIN memory_entries e ON e.id = c.entry_id"
           " WHERE c.embedding IS NOT NULL" + where)
    best = {}
    for row in conn.execute(sql, list(params)).fetchall():
        if not row["emb"]:
            continue
        sim = cosine(qvec, unpack_vec(row["emb"]))
        eid = row["eid"]
        if eid not in best or sim > best[eid]:
            best[eid] = sim
    ranked = sorted(best.items(), key=lambda kv: (-kv[1], kv[0]))
    return ranked[:limit]


def hybrid_search(conn, qtext: str, where: str, params: list, limit: int = 10,
                  w_fts: float = 1.0, w_vec: float = 1.0, k: int = RRF_K) -> list:
    """
    Fusão Reciprocal Rank Fusion em SQL com funções de janela:
        score(d) = Σ_m  w_m / (k + r_m(d)),  k = 60
    onde r_m(d) é o posto do documento d no método m (1-based).
    """
    fts = fts_search(conn, qtext, where, params, limit=max(limit * 10, 100))
    vec = vector_search(conn, qtext, where, params, limit=max(limit * 10, 100))

    conn.execute("DROP TABLE IF EXISTS temp.fts_scores")
    conn.execute("DROP TABLE IF EXISTS temp.vec_scores")
    conn.execute("CREATE TEMP TABLE fts_scores(eid INTEGER PRIMARY KEY, s REAL)")
    conn.execute("CREATE TEMP TABLE vec_scores(eid INTEGER PRIMARY KEY, sim REAL)")
    conn.executemany("INSERT OR REPLACE INTO fts_scores(eid, s) VALUES (?,?)", fts)
    conn.executemany("INSERT OR REPLACE INTO vec_scores(eid, sim) VALUES (?,?)", vec)

    sql = """
    WITH fts_ranked AS (
        SELECT eid, ROW_NUMBER() OVER (ORDER BY s ASC) AS r FROM fts_scores
    ),
    vec_ranked AS (
        SELECT eid, ROW_NUMBER() OVER (ORDER BY sim DESC) AS r FROM vec_scores
    ),
    all_ranks AS (
        SELECT eid, r, 'fts' AS m FROM fts_ranked
        UNION ALL
        SELECT eid, r, 'vec' AS m FROM vec_ranked
    )
    SELECT a.eid AS eid,
           SUM(CASE a.m WHEN 'fts' THEN :wf ELSE :wv END / (:k + a.r)) AS rrf,
           MIN(CASE a.m WHEN 'fts' THEN a.r END) AS fts_rank,
           MIN(CASE a.m WHEN 'vec' THEN a.r END) AS vec_rank
    FROM all_ranks a
    GROUP BY a.eid
    ORDER BY rrf DESC, eid ASC
    LIMIT :lim
    """
    rows = conn.execute(sql, {"wf": w_fts, "wv": w_vec, "k": k, "lim": limit}).fetchall()
    sim_map = dict(vec)
    score_map = dict(fts)
    out = []
    for r in rows:
        out.append({
            "eid": r["eid"],
            "rrf": r["rrf"],
            "fts_rank": r["fts_rank"],
            "vec_rank": r["vec_rank"],
            "fts_score": score_map.get(r["eid"]),
            "vec_sim": sim_map.get(r["eid"]),
        })
    return out


def recency_score(recorded_at: str, now: str = None) -> float:
    try:
        t0 = datetime.fromisoformat(recorded_at)
        t1 = datetime.fromisoformat(now or now_iso())
        days = max(0.0, (t1 - t0).total_seconds() / 86400.0)
    except Exception:
        return 0.5
    return 1.0 / (1.0 + days / 30.0)


def budgeted_selection(order: list, rows: dict, scores: dict, budget: int,
                       top: int, has_query: bool, header_overhead: int = 40):
    """
    Working memory: seleção gulosa de excertos por relevância+recência dentro do
    orçamento de tokens estimados. Entra quem couber; um excerto grande nunca
    bloqueia os seguintes (usa-se `continue`, não `break`).
    Devolve [(combinado, recência, relevância, row), ...].
    """
    max_score = max(scores.values()) if scores else 1.0
    chosen, used = [], 0
    for eid in order:
        r = rows.get(eid)
        if r is None:
            continue
        rel = (scores.get(eid, 0.0) / max_score) if (has_query and max_score) else 0.5
        rec = recency_score(r["recorded_at"])
        combined = 0.7 * rel + 0.3 * rec
        cost = est_tokens(r["content"]) + header_overhead
        if used + cost > budget:
            continue
        used += cost
        chosen.append((combined, rec, rel, r))
        if len(chosen) >= top:
            break
    return chosen


# ---------------------------------------------------------------- apresentação
def fmt_validity(row, now: str = None) -> str:
    now = now or now_iso()
    if row["superseded_by"]:
        return f"SUPERADO por #{row['superseded_by']}"
    if row["valid_until"]:
        if row["valid_until"] <= now:
            return f"EXPIRADO ({row['valid_until']})"
        return f"válido até {row['valid_until']}"
    if row["valid_from"]:
        return f"válido desde {row['valid_from']}"
    return "válido"


def entry_lines(row, extra: str = None) -> str:
    tags = row["tags"] or ""
    head = (f"── #{row['id']} · {row['memory_type']} · origem:{row['origin_class']}"
            f" · {fmt_validity(row)}")
    if row["source"]:
        head += f" · fonte: {row['source']}"
    if tags:
        head += f" · tags: {tags}"
    if extra:
        head += f"\n   {extra}"
    return head + "\n" + row["content"].strip()


# ----------------------------------------------------------------------- comandos
def cmd_init(args) -> int:
    conn, path, backend = connect(args.db)
    conn.commit()
    wal = conn.execute("PRAGMA journal_mode").fetchone()[0]
    emit(f"OK: esquema CoALA pronto em {path}\n"
         f"  modo journal={wal} · backend vetorial={backend} · FTS5 disponível")
    conn.close()
    return 0


def cmd_add(args) -> int:
    if not (args.content or "").strip():
        raise UsageError("--content vazio", "fornece o texto do conhecimento a guardar")
    conn, path, backend = connect(args.db)
    ts = now_iso()
    origin = args.origin
    if origin != "untrusted" and args.source:
        # conteúdo web marcado automaticamente como não-confiável
        if re.match(r"^https?://", args.source.strip(), re.I) and args.origin == "agent":
            origin = "untrusted"

    entry_id, superseded = insert_entry(conn, backend, args.type, args.content.strip(), origin,
                                        key=args.key, source=args.source, tags=args.tags,
                                        valid_from=args.valid_from, valid_until=args.valid_until)

    add_provenance(conn, entry_id,
                   f"Registado via CLI em {ts}"
                   + (f"; suplanta {', '.join('#%d' % i for i in superseded)}" if superseded else ""))

    entity_ids = []
    if args.entities:
        names = [n.strip() for n in re.split(r"[,;]", args.entities) if n.strip()]
        entity_ids = ensure_entities(conn, names)
        for a, b in zip(entity_ids, entity_ids[1:]):
            link_entities(conn, a, b, "co-ocorre")

    conn.commit()
    conn.close()
    payload = {"ok": True, "id": entry_id, "type": args.type, "origin": origin,
               "superseded": superseded, "entities": entity_ids,
               "supersession_key": args.key, "db": path}
    if args.json:
        emit(json.dumps(payload, ensure_ascii=False))
    else:
        msg = f"OK: registo #{entry_id} ({args.type}, origem:{origin}) gravado em {path}"
        if superseded:
            msg += f"\n  supersessão: suplantou {', '.join('#%d' % i for i in superseded)} (chave: {args.key})"
        if entity_ids:
            msg += f"\n  entidades ligadas: {len(entity_ids)}"
        emit(msg)
    return 0


def cmd_search(args) -> int:
    conn, path, backend = connect(args.db)
    tags = [t for t in (args.tags or "").split(",") if t.strip()]
    where, params = build_filter(args.type, tags, args.include_superseded, args.include_expired)
    w_fts = args.w_fts if args.w_fts is not None else float(os.environ.get(W_FTS_ENV, "1.0"))
    w_vec = args.w_vec if args.w_vec is not None else float(os.environ.get(W_VEC_ENV, "1.0"))
    fused = hybrid_search(conn, args.query, where, params, limit=args.limit,
                          w_fts=w_fts, w_vec=w_vec)
    ids = [f["eid"] for f in fused]
    rows = {}
    if ids:
        qmarks = ",".join("?" * len(ids))
        for r in conn.execute(f"SELECT * FROM memory_entries WHERE id IN ({qmarks})", ids).fetchall():
            rows[r["id"]] = r

    if args.json:
        out = []
        for f in fused:
            r = rows[f["eid"]]
            out.append({
                "id": r["id"], "type": r["memory_type"], "origin": r["origin_class"],
                "content": redact(r["content"]), "source": r["source"], "tags": r["tags"],
                "valid_from": r["valid_from"], "valid_until": r["valid_until"],
                "superseded_by": r["superseded_by"], "recorded_at": r["recorded_at"],
                "score": {"rrf": round(f["rrf"], 6), "fts_rank": f["fts_rank"],
                          "vec_rank": f["vec_rank"], "fts_bm25": f["fts_score"],
                          "vec_cosine": f["vec_sim"]},
            })
        emit(json.dumps({"query": args.query, "backend": backend, "results": out},
                        ensure_ascii=False))
    else:
        if not fused:
            emit(f"Sem resultados para {args.query!r} (base: {path}).\n"
                 "  Dicas: termos diferentes, `--include-superseded`, ou `add` primeiro.")
        else:
            blocks = [f"Resultados para {args.query!r} — fusão RRF (k={RRF_K}, w_fts={w_fts},"
                      f" w_vec={w_vec}) · backend vetorial: {backend}"]
            for f in fused:
                r = rows[f["eid"]]
                extra = (f"score rrf={f['rrf']:.4f} · "
                         f"fts#{f['fts_rank'] if f['fts_rank'] is not None else '–'}")
                if f["vec_rank"] is not None and f["vec_sim"] is not None:
                    extra += f" · vec#{f['vec_rank']} (cos={f['vec_sim']:.3f})"
                blocks.append(entry_lines(r, extra))
            emit("\n\n".join(blocks))
    conn.close()
    return 0


def cmd_recall(args) -> int:
    conn, path, backend = connect(args.db)
    tags = [t for t in (args.tags or "").split(",") if t.strip()]
    where, params = build_filter(args.type, tags, args.include_superseded, args.include_expired)
    budget = max(1, args.budget)

    if args.query:
        fused = hybrid_search(conn, args.query, where, params, limit=max(args.top * 4, 40),
                              w_fts=1.0, w_vec=1.0)
        scores = {f["eid"]: f["rrf"] for f in fused}
        order = [f["eid"] for f in fused]
    else:
        rows = conn.execute(
            "SELECT e.id AS id FROM memory_entries e WHERE 1=1" + where +
            " ORDER BY e.recorded_at DESC LIMIT ?", list(params) + [max(args.top * 6, 60)]).fetchall()
        order = [r["id"] for r in rows]
        scores = {}

    if not order:
        emit("(working memory vazia — nada recuperado com estes filtros)")
        conn.close()
        return 0

    qmarks = ",".join("?" * len(order))
    rows = {r["id"]: r for r in conn.execute(
        f"SELECT * FROM memory_entries WHERE id IN ({qmarks})", order).fetchall()}

    chosen = budgeted_selection(order, rows, scores, budget, args.top, bool(args.query))
    used = sum(est_tokens(r["content"]) + 40 for _, _, _, r in chosen)

    if args.json:
        payload = {
            "budget_tokens": budget, "used_tokens": used, "count": len(chosen),
            "items": [{"id": r["id"], "type": r["memory_type"], "origin": r["origin_class"],
                       "content": redact(r["content"]), "tags": r["tags"], "source": r["source"],
                       "recorded_at": r["recorded_at"], "valid_until": r["valid_until"],
                       "score": {"combined": round(c, 4), "relevance": round(rel, 4),
                                 "recency": round(rec, 4)}}
                      for c, rec, rel, r in chosen],
        }
        emit(json.dumps(payload, ensure_ascii=False))
    else:
        blocks = [f"# Working Memory (coala recall) — {used}/{budget} tokens estimados,"
                  f" {len(chosen)} excertos · {path}"]
        for c, rec, rel, r in chosen:
            blocks.append(entry_lines(r, f"score={c:.3f} (rel={rel:.2f} · rec={rec:.2f})"))
        emit("\n\n".join(blocks))
    conn.close()
    return 0


def cmd_graph(args) -> int:
    conn, path, backend = connect(args.db)
    node = conn.execute("SELECT id, name, kind FROM entity_nodes WHERE LOWER(name)=LOWER(?)",
                        (args.entity,)).fetchone()
    if node is None:
        raise CoalaError(f"a entidade {args.entity!r} não existe em {path}",
                         "cria-a com `add --entities \"nome,...\"` ou `link <src> <rel> <dst>`")
    depth = max(1, args.depth)
    sql = """
    WITH RECURSIVE reach(id, name, kind, depth, path, rel_from) AS (
        SELECT id, name, kind, 0, ',' || id || ',', NULL
        FROM entity_nodes WHERE id = :root
        UNION ALL
        SELECT n.id, n.name, n.kind, r.depth + 1, r.path || n.id || ',', e.rel
        FROM reach r
        JOIN (
            SELECT src AS a, dst AS b, rel FROM entity_edges
            UNION
            SELECT dst AS a, src AS b, rel FROM entity_edges
        ) e ON e.a = r.id
        JOIN entity_nodes n ON n.id = e.b
        WHERE r.depth < :depth
          AND instr(r.path, ',' || n.id || ',') = 0
    )
    SELECT id, name, kind, depth, rel_from FROM reach ORDER BY depth, name
    """
    rows = conn.execute(sql, {"root": node["id"], "depth": depth}).fetchall()
    if args.json:
        emit(json.dumps({"entity": args.entity, "depth": depth,
                         "nodes": [{"name": r["name"], "kind": r["kind"], "depth": r["depth"],
                                    "via_rel": r["rel_from"]} for r in rows]},
                        ensure_ascii=False))
    else:
        lines = [f"Grafo a partir de {node['name']!r} (profundidade ≤ {depth}, travessia CTE recursiva):"]
        for r in rows:
            pad = "  " * r["depth"]
            via = f"  ← rel: {r['rel_from']}" if r["rel_from"] else "  (raiz)"
            lines.append(f"{pad}{'└─ ' if r['depth'] else ''}{r['name']}"
                         f" [{r['kind'] or 'entidade'}] d={r['depth']}{via}")
        emit("\n".join(lines))
    conn.close()
    return 0


def cmd_link(args) -> int:
    conn, path, backend = connect(args.db)
    ids = ensure_entities(conn, [args.src, args.dst])
    created = link_entities(conn, ids[0], ids[1], args.rel)
    conn.commit()
    conn.close()
    if args.json:
        emit(json.dumps({"ok": True, "src": args.src, "rel": args.rel, "dst": args.dst,
                         "created": created}, ensure_ascii=False))
    else:
        estado = "criada" if created else "já existia"
        emit(f"OK: aresta {args.src} --{args.rel}--> {args.dst} ({estado})")
    return 0


def cmd_supersede(args) -> int:
    if not (args.content or "").strip():
        raise UsageError("--content vazio", "fornece o novo conteúdo do facto")
    conn, path, backend = connect(args.db)
    old = conn.execute("SELECT * FROM memory_entries WHERE id=?", (args.id,)).fetchone()
    if old is None:
        raise CoalaError(f"o registo #{args.id} não existe em {path}",
                         "confirma o id com `search` ou `stats`")
    if old["superseded_by"] is not None:
        raise CoalaError(
            f"o registo #{args.id} já foi suplantado por #{old['superseded_by']}",
            "suplanta a versão ativa ou usa `search --include-superseded` para ver o histórico")
    ts = now_iso()
    new_id, _auto = insert_entry(conn, backend, old["memory_type"], args.content.strip(),
                                 args.origin or old["origin_class"], key=old["supersession_key"],
                                 source=args.source or old["source"], tags=args.tags or old["tags"],
                                 valid_from=args.valid_from or ts, valid_until=args.valid_until)
    supersede_entry(conn, old["id"], new_id, ts)
    add_provenance(conn, new_id, f"Substituição explícita de #{old['id']} via `supersede` em {ts}")
    conn.commit()
    conn.close()
    if args.json:
        emit(json.dumps({"ok": True, "old_id": old["id"], "new_id": new_id,
                         "supersession_key": old["supersession_key"]}, ensure_ascii=False))
    else:
        emit(f"OK: #{old['id']} suplantado por #{new_id} ({old['memory_type']}).\n"
             f"  o antigo ficou com superseded_by=#{new_id} e valid_until={ts}")
    return 0


def cmd_stats(args) -> int:
    conn, path, backend = connect(args.db)
    now = now_iso()
    total = conn.execute("SELECT COUNT(*) AS n FROM memory_entries").fetchone()["n"]
    by_type = {r["memory_type"]: r["n"] for r in conn.execute(
        "SELECT memory_type, COUNT(*) AS n FROM memory_entries GROUP BY memory_type").fetchall()}
    by_origin = {r["origin_class"]: r["n"] for r in conn.execute(
        "SELECT origin_class, COUNT(*) AS n FROM memory_entries GROUP BY origin_class").fetchall()}
    superseded = conn.execute(
        "SELECT COUNT(*) AS n FROM memory_entries WHERE superseded_by IS NOT NULL").fetchone()["n"]
    expired = conn.execute(
        "SELECT COUNT(*) AS n FROM memory_entries WHERE superseded_by IS NULL"
        " AND valid_until IS NOT NULL AND valid_until <= ?", (now,)).fetchone()["n"]
    active = total - superseded - expired
    chunks_n = conn.execute("SELECT COUNT(*) AS n FROM chunks").fetchone()["n"]
    ents = conn.execute("SELECT COUNT(*) AS n FROM entity_nodes").fetchone()["n"]
    edges = conn.execute("SELECT COUNT(*) AS n FROM entity_edges").fetchone()["n"]
    size = 0
    for suffix in ("", "-wal", "-shm"):
        try:
            size += os.path.getsize(path + suffix)
        except OSError:
            pass
    conn.close()
    data = {
        "db": path, "size_bytes": size, "backend_vector": backend,
        "entries": {"total": total, "active": active, "superseded": superseded,
                    "expired": expired},
        "by_type": by_type, "by_origin": by_origin,
        "chunks": chunks_n, "entities": ents, "edges": edges,
    }
    if args.json:
        emit(json.dumps(data, ensure_ascii=False))
    else:
        human = f"{size / 1024:.1f} KB" if size < 1024 * 1024 else f"{size / (1024 * 1024):.2f} MB"
        lines = [
            f"Base de dados: {path} ({human}, WAL ativo)",
            f"Backend vetorial: {backend}",
            f"Registos: {total} total · {active} ativos · {superseded} superados · {expired} expirados",
            "  por tipo:    " + ("  ".join(f"{k}={v}" for k, v in sorted(by_type.items())) or "—"),
            "  por origem:  " + ("  ".join(f"{k}={v}" for k, v in sorted(by_origin.items())) or "—"),
            f"Chunks indexados: {chunks_n} · entidades: {ents} · arestas: {edges}",
        ]
        emit("\n".join(lines))
    return 0


def cmd_export(args) -> int:
    conn, path, backend = connect(args.db)
    entries = conn.execute("SELECT * FROM memory_entries ORDER BY id").fetchall()
    prov = {r["entry_id"]: r["note"] for r in
            conn.execute("SELECT * FROM provenance").fetchall()}
    edges = conn.execute(
        "SELECT s.name AS src, e.rel AS rel, d.name AS dst"
        " FROM entity_edges e JOIN entity_nodes s ON s.id=e.src"
        " JOIN entity_nodes d ON d.id=e.dst").fetchall()

    if args.format == "json":
        payload = {
            "db": path, "generated_at": now_iso(), "backend_vector": backend,
            "entries": [{
                "id": r["id"], "type": r["memory_type"], "origin": r["origin_class"],
                "content": redact(r["content"]), "supersession_key": r["supersession_key"],
                "superseded_by": r["superseded_by"], "recorded_at": r["recorded_at"],
                "valid_from": r["valid_from"], "valid_until": r["valid_until"],
                "source": r["source"], "tags": r["tags"],
                "provenance": redact(prov.get(r["id"]) or ""),
            } for r in entries],
            "edges": [dict(e) for e in edges],
        }
        emit(json.dumps(payload, ensure_ascii=False))
    else:
        groups = {"episodic": "Memória Episódica", "semantic": "Memória Semântica",
                  "procedural": "Memória Procedimental"}
        lines = [f"# Exportação CoALA — {path} — {now_iso()}",
                 "> Valores com aspeto de segredo aparecem mascarados.", ""]
        for mtype, title in groups.items():
            rows = [r for r in entries if r["memory_type"] == mtype]
            lines.append(f"## {title} ({len(rows)})")
            for r in rows:
                lines.append(f"### #{r['id']} · {r['origin_class']} · {fmt_validity(r)}"
                             f" · registado {r['recorded_at']}")
                if r["source"]:
                    lines.append(f"- fonte: {r['source']}")
                if r["tags"]:
                    lines.append(f"- tags: {r['tags']}")
                if r["supersession_key"]:
                    sup = f"- chave de supersessão: `{r['supersession_key']}`"
                    sup += (f" · suplantado por #{r['superseded_by']}" if r["superseded_by"]
                            else " · versão ativa")
                    lines.append(sup)
                if r["id"] in prov:
                    lines.append(f"- proveniência: {redact(prov[r['id']])}")
                lines.append("")
                lines.append(redact(r["content"].strip()))
                lines.append("")
            lines.append("")
        if edges:
            lines.append("## Grafo de entidades")
            for e in edges:
                lines.append(f"- {e['src']} --{e['rel']}--> {e['dst']}")
        emit("\n".join(lines))
    conn.close()
    return 0


# --------------------------------------------------------------------- selftest
def run_selftest() -> int:
    tmp = tempfile.mkdtemp(prefix="coala-selftest-")
    fake_db = os.path.join(tmp, "coala.sqlite")
    real_env = os.environ.get(DB_ENV)
    os.environ[DB_ENV] = fake_db
    results = []

    def check(name: str, cond: bool, detail: str = ""):
        results.append((name, bool(cond), detail))
        estado = "PASS" if cond else "FAIL"
        print(f"  [{estado}] {name}" + (f" — {detail}" if detail and not cond else ""))

    print(f"— coala selftest (DB temporário: {fake_db}; o DB real NUNCA é tocado)")
    try:
        conn, path, backend = connect(fake_db)

        # 1. init idempotente + esquema
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type IN ('table','view')").fetchall()}
        needed = {"memory_entries", "entity_nodes", "entity_edges", "chunks",
                  "chunks_fts", "provenance"}
        check("01 init cria o esquema completo", needed <= tables, f"faltam: {needed - tables}")
        init_schema(conn)  # segunda vez: idempotente
        check("02 init é idempotente", True)

        # 3. inserção episódica
        ep_id, _ = insert_entry(conn, backend, "episodic",
                                "2026-09-25: deploy do worker de cache concluído sem erros.",
                                "agent", tags="deploy,cache", source="sessao-42")
        row = conn.execute("SELECT * FROM memory_entries WHERE id=?", (ep_id,)).fetchone()
        check("03 add episódico insere registo", row is not None and row["memory_type"] == "episodic")

        # 4. semântica com proveniência
        s1, _ = insert_entry(conn, backend, "semantic", "A API de pagamentos usa a porta 8080.",
                             "owner", key="api-porta", tags="api", source="decisao-reuniao")
        check("04 add semântico regista proveniência",
              conn.execute("SELECT 1 FROM provenance WHERE entry_id=?", (s1,)).fetchone() is not None)

        # 5. supersessão por chave
        s2, sup_ids = insert_entry(conn, backend, "semantic",
                                   "A API de pagamentos passou a usar a porta 8081.",
                                   "owner", key="api-porta", tags="api")
        old = conn.execute("SELECT * FROM memory_entries WHERE id=?", (s1,)).fetchone()
        check("05 supersessão por chave marca o anterior",
              old["superseded_by"] == s2 and old["valid_until"] is not None and s1 in sup_ids)
        check("06 proveniência da supersessão registada",
              "Suplantado" in (conn.execute("SELECT note FROM provenance WHERE entry_id=?",
                                            (s1,)).fetchone() or {"note": ""})["note"])

        # 7. supersede explícito (caminho do comando `supersede`)
        pr_id, _ = insert_entry(conn, backend, "procedural",
                                "Deploy: `wrangler deploy --env prod` a partir de /srv/api.",
                                "agent", tags="deploy,cloudflare")
        pr2_id, _ = insert_entry(conn, backend, "procedural",
                                 "Deploy: `wrangler deploy --env prod` (v2).",
                                 "agent", tags="deploy,cloudflare", source="revisao")
        fez = supersede_entry(conn, pr_id, pr2_id, now_iso())
        old_pr = conn.execute("SELECT * FROM memory_entries WHERE id=?", (pr_id,)).fetchone()
        check("07 supersede explícito substitui o facto",
              fez and old_pr["superseded_by"] == pr2_id)

        # 8. embeddings determinísticos e normalizados
        v1 = embed_text("memória persistente do agente")
        v2 = embed_text("memória persistente do agente")
        norm = sum(x * x for x in v1) ** 0.5
        check("08 embedding determinístico e normalizado",
              v1 == v2 and abs(norm - 1.0) < 1e-6 and len(v1) == EMBED_DIMS,
              f"norm={norm:.6f} dims={len(v1)}")

        # 9. busca vetorial isola o ranking (sem depender do FTS)
        va = embed_text("a api de pagamentos usa a porta")
        vb = embed_text("deploy do worker de cache")
        sa = cosine(va, embed_text("A API de pagamentos usa a porta 8080."))
        sb = cosine(va, embed_text("deploy do worker de cache"))
        check("09 busca vetorial ordena por semelhança de cosseno", sa > sb > 0,
              f"cos(alvo)={sa:.3f} cos(ruído)={sb:.3f}")
        vres = vector_search(conn, "api pagamentos porta", "", [], limit=5)
        check("10 vector_search devolve pares (eid, sim)",
              len(vres) >= 2 and all(0.0 <= s <= 1.0 for _, s in vres))

        # 11. busca FTS (léxico)
        fres = fts_search(conn, "porta 8081", "", [], limit=5)
        check("11 busca FTS5 encontra o facto ativo por termo",
              any(eid == s2 for eid, _ in fres), f"resultados: {[e for e, _ in fres]}")

        # 12. fusão RRF via SQL/janela
        fused = hybrid_search(conn, "api pagamentos porta 8081", "", [], limit=5)
        check("12 RRF funde FTS+vetor e ranqueia",
              len(fused) >= 1 and fused[0]["eid"] == s2 and fused[0]["rrf"] > 0,
              f"ordem: {[f['eid'] for f in fused]}")

        # 13. canal vetorial isolado (w_fts=0: só o cosseno decide)
        vec_only = hybrid_search(conn, "worker cache", "", [], limit=5, w_fts=0.0, w_vec=1.0)
        vec_order = [eid for eid, _ in vector_search(conn, "worker cache", "", [], limit=5)]
        check("13 canal vetorial decide sozinho quando w_fts=0",
              [f["eid"] for f in vec_only] == vec_order and ep_id in vec_order,
              f"rrf={[f['eid'] for f in vec_only]} vec={vec_order}")

        # 14. orçamento do recall (função real de seleção)
        long_ids = []
        for i in range(6):
            eid, _ = insert_entry(conn, backend, "episodic",
                                  f"nota de teste para o orçamento nº{i} " * 8, "system")
            long_ids.append(eid)
        qmarks = ",".join("?" * len(long_ids))
        lrows = {r["id"]: r for r in conn.execute(
            f"SELECT * FROM memory_entries WHERE id IN ({qmarks})", long_ids).fetchall()}
        chosen = budgeted_selection(long_ids, lrows, {}, budget=200, top=99, has_query=False)
        used = sum(est_tokens(r["content"]) + 40 for _, _, _, r in chosen)
        check("14 orçamento do recall respeita o limite de tokens",
              used <= 200 and 0 < len(chosen) < 6, f"used={used} escolhidos={len(chosen)}")

        # 15. redação de segredos
        secret_id, _ = insert_entry(conn, backend, "procedural",
                                    "Chave Stripe: sk-teste1234567890abcd; webhook whsec_abcdef123456;"
                                    " auth cfut_zzzzzzzzzzzz", "untrusted")
        row = conn.execute("SELECT content FROM memory_entries WHERE id=?", (secret_id,)).fetchone()
        masked = redact(row["content"])
        leak_free = all(tok not in masked for tok in
                        ("sk-teste1234567890abcd", "whsec_abcdef123456", "cfut_zzzzzzzzzzzz"))
        check("15 redação mascara segredos (sk-/whsec_/cfut_)",
              leak_free and masked.count("[REDACTADO]") == 3, masked[:80])

        # 16. redação aplicada na SAÍDA real dos comandos (export md/json + recall)
        conn.commit()  # o export/recall abrem outra ligação: os dados têm de estar gravados
        class _Args:
            pass
        buf_out, buf_err = io.StringIO(), io.StringIO()
        old_out, old_err = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = buf_out, buf_err
        try:
            a = _Args()
            a.db, a.format = fake_db, "md"
            cmd_export(a)
            a = _Args()
            a.db, a.format = fake_db, "json"
            cmd_export(a)
            a = _Args()
            (a.db, a.query, a.type, a.tags, a.budget, a.top,
             a.include_superseded, a.include_expired, a.json) = (
                fake_db, "chave stripe webhook", None, None, 2000, 20, True, True, False)
            cmd_recall(a)
        finally:
            sys.stdout, sys.stderr = old_out, old_err
        saida = buf_out.getvalue()
        secretos = ("sk-teste1234567890abcd", "whsec_abcdef123456", "cfut_zzzzzzzzzzzz")
        check("16 export+recall nunca imprimem segredos (md+json)",
              all(s not in saida for s in secretos) and "[REDACTADO]" in saida,
              f"vazamento: {[s for s in secretos if s in saida]}")

        conn.commit()
        conn.close()

        # 17. isolamento: o DB temporário existe e a limpeza remove tudo
        check("17 DB temporário isolado do DB real", os.path.exists(fake_db))
    except Exception as exc:  # pragma: no cover - rede de segurança do selftest
        check("erro inesperado no selftest", False, repr(exc))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if real_env is None:
            os.environ.pop(DB_ENV, None)
        else:
            os.environ[DB_ENV] = real_env
        check("18 limpeza completa da fixture (nada fica em /tmp)", not os.path.exists(tmp))

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\nSELFTEST: {passed}/{total} PASS" + ("" if passed == total else " — HÁ FALHAS"))
    return 0 if passed == total else 1


# ------------------------------------------------------------------------ CLI
class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise UsageError(f"uso inválido ({message})",
                         "executa `python3 scripts/coala.py --help` para ver a sintaxe correta")


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(
        prog="coala.py",
        description="Motor de memória persistente CoALA (SQLite): episódica, semântica, "
                    "procedimental + working memory orçamentada.",
        epilog="Flags globais (em qualquer posição): --json · --db <caminho>. "
               "Env: COALA_DB, COALA_RRF_W_FTS, COALA_RRF_W_VEC.")
    p.add_argument("--selftest", action="store_true",
                   help="corre testes determinísticos OFFLINE em DB temporário")
    sub = p.add_subparsers(dest="cmd", metavar="<comando>")

    sp = sub.add_parser("init", help="cria o esquema (idempotente)")
    sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("add", help="insere um registo de memória")
    sp.add_argument("--type", required=True, choices=["episodic", "semantic", "procedural"],
                    help="tipo de memória CoALA")
    sp.add_argument("--content", required=True, help="texto do conhecimento")
    sp.add_argument("--origin", default="agent", choices=["owner", "agent", "untrusted", "system"],
                    help="classe de proveniência (web → use untrusted)")
    sp.add_argument("--key", dest="key", default=None,
                    help="chave de supersessão: repetir a chave suplanta o registo ativo anterior")
    sp.add_argument("--source", default=None, help="URL/caminho/conversa de origem")
    sp.add_argument("--tags", default=None, help="tags separadas por vírgula")
    sp.add_argument("--valid-from", default=None, help="quando o facto passou a valer (ISO)")
    sp.add_argument("--valid-until", default=None, help="quando deixa de valer (ISO; NULL=ainda válido)")
    sp.add_argument("--entities", default=None,
                    help="entidades separadas por vírgula a criar/ligar no grafo")
    sp.set_defaults(func=cmd_add)

    sp = sub.add_parser("search", help="busca híbrida FTS5+vetorial com fusão RRF")
    sp.add_argument("query", help="consulta em linguagem natural")
    sp.add_argument("--type", default=None, choices=["episodic", "semantic", "procedural"])
    sp.add_argument("--tags", default=None, help="filtra por tags (CSV)")
    sp.add_argument("--limit", type=int, default=10, help="máximo de resultados (predef: 10)")
    sp.add_argument("--w-fts", dest="w_fts", type=float, default=None, help="peso RRF do canal FTS")
    sp.add_argument("--w-vec", dest="w_vec", type=float, default=None, help="peso RRF do canal vetorial")
    sp.add_argument("--include-superseded", action="store_true", help="inclui registos suplantados")
    sp.add_argument("--include-expired", action="store_true", help="inclui registos expirados")
    sp.set_defaults(func=cmd_search)

    sp = sub.add_parser("recall", help="materializa working memory orçamentada para um prompt")
    sp.add_argument("query", nargs="?", default=None, help="consulta opcional de relevância")
    sp.add_argument("--type", default=None, choices=["episodic", "semantic", "procedural"])
    sp.add_argument("--tags", default=None, help="filtra por tags (CSV)")
    sp.add_argument("--budget", type=int, default=DEFAULT_BUDGET,
                    help="orçamento em tokens estimados (predef: 2000)")
    sp.add_argument("--top", type=int, default=12, help="máximo de excertos (predef: 12)")
    sp.add_argument("--include-superseded", action="store_true")
    sp.add_argument("--include-expired", action="store_true")
    sp.set_defaults(func=cmd_recall)

    sp = sub.add_parser("graph", help="travessia de grafo de entidades (CTE recursiva)")
    sp.add_argument("entity", help="nome da entidade raiz")
    sp.add_argument("--depth", type=int, default=2, help="profundidade máxima (predef: 2)")
    sp.set_defaults(func=cmd_graph)

    sp = sub.add_parser("link", help="cria uma aresta explícita entre entidades")
    sp.add_argument("src", help="entidade de origem")
    sp.add_argument("rel", help="relação (ex.: usa, depende_de, substitui)")
    sp.add_argument("dst", help="entidade de destino")
    sp.set_defaults(func=cmd_link)

    sp = sub.add_parser("supersede", help="substitui explicitamente um facto por outro")
    sp.add_argument("id", type=int, help="id do registo a suplantar")
    sp.add_argument("--content", required=True, help="novo conteúdo")
    sp.add_argument("--origin", default=None, choices=["owner", "agent", "untrusted", "system"])
    sp.add_argument("--source", default=None)
    sp.add_argument("--tags", default=None)
    sp.add_argument("--valid-from", default=None)
    sp.add_argument("--valid-until", default=None)
    sp.set_defaults(func=cmd_supersede)

    sp = sub.add_parser("stats", help="contagens por tipo/proveniência/validade + tamanho do DB")
    sp.set_defaults(func=cmd_stats)

    sp = sub.add_parser("export", help="dump legível para revisão humana (segredos mascarados)")
    sp.add_argument("--format", default="md", choices=["md", "json"])
    sp.set_defaults(func=cmd_export)
    return p


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    json_mode = False
    db_override = None
    selftest = False
    rest = []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--json":
            json_mode = True
        elif a == "--selftest":
            selftest = True
        elif a == "--db":
            i += 1
            if i >= len(argv):
                raise UsageError("--db exige um caminho",
                                 "usa `--db /caminho/coala.sqlite` ou a env COALA_DB")
            db_override = argv[i]
        elif a.startswith("--db="):
            db_override = a.split("=", 1)[1]
        else:
            rest.append(a)
        i += 1

    if selftest:
        return run_selftest()

    parser = build_parser()
    args = parser.parse_args(rest)
    args.json = json_mode
    args.db = db_override

    if not getattr(args, "cmd", None):
        parser.print_help()
        raise UsageError("nenhum comando indicado",
                         "usa `init`, `add`, `search`, `recall`, `graph`, `supersede`, `stats`,"
                         " `export` ou `--selftest`")
    return args.func(args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except CoalaError as exc:
        sys.stderr.write(exc.render() + "\n")
        sys.exit(exc.exit_code)
    except KeyboardInterrupt:
        sys.stderr.write("Erro: interrompido pelo utilizador — Solução: reexecuta o comando\n")
        sys.exit(1)
    except BrokenPipeError:
        sys.exit(1)
    except sqlite3.Error as exc:
        sys.stderr.write(f"Erro: falha de SQLite ({exc}) — "
                         "Solução: verifica o estado do ficheiro DB e as permissões\n")
        sys.exit(1)
