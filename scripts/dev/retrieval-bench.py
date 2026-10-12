#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
retrieval-bench.py — bancada de recuperação por ITEM CONHECIDO sobre uma base CoALA real.

Mede se a busca encontra um registo a partir de termos do próprio registo, em quatro formas de consulta
(termos raros · pergunta em PT com stopwords · título da secção · pedaços de um identificador camelCase),
com semente fixa. Serve para comparar motores/variantes na MESMA base — foi assim que se mediu que o canal
vetorial hashing-256 das v1–2 degradava o BM25 (references/pesquisa-2026-10.md).

A base é ABERTA PARA ESCRITA pelo motor (migração de esquema): passa sempre uma CÓPIA, nunca a base viva:
    python3 -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d)" \
        <projeto>/.agents/<skill>/memory/coala.sqlite /caminho/copia.sqlite
    python3 scripts/dev/retrieval-bench.py scripts/coala.py /caminho/copia.sqlite [N=200]

Limite: as consultas são léxicas por construção (favorecem o BM25); não mede paráfrases.
"""
import collections
import importlib.util
import random
import re
import sys
import time

if len(sys.argv) < 3:
    sys.exit(__doc__)
eng_path, db = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 200
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("eng", eng_path)
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
conn, path, backend = E.connect_path(db)
where, params = E.build_filter()
rows = conn.execute("SELECT e.id, e.content, e.source FROM memory_entries e WHERE 1=1" + where, params).fetchall()
print(f"motor v{E.ENGINE_VERSION} · {db.split('/')[-1]} · {len(rows)} registos ativos · {backend}")


def tok(s):
    return re.findall(r"[0-9A-Za-zÀ-ÿ]+", s.lower())


df = collections.Counter()
for r in rows:
    df.update(set(tok(r["content"])))
rng = random.Random(7)
sample = rng.sample(rows, min(N, len(rows)))


def keywords(r, k=4):
    ts = [t for t in set(tok(r["content"])) if len(t) >= 4 and 2 <= df[t] <= max(3, len(rows) // 50) and not t.isdigit()]
    if len(ts) < 2:
        return None
    ts.sort(key=lambda t: df[t])
    return rng.sample(ts[: max(k * 3, 8)], min(k, len(ts)))


def heading(r):
    m = re.match(r"^(#{1,4})\s+(.+)$", r["content"].strip().split("\n")[0])
    return m.group(2).strip() if m else None


def camel_parts(r):
    ids = re.findall(r"\b[a-z]+(?:[A-Z][a-z0-9]+)+\b|\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]+)+\b", r["content"])
    ids = [i for i in ids if df[i.lower()] <= 5]
    if not ids:
        return None
    parts = re.findall(r"[A-Z]?[a-z0-9]+|[A-Z]+(?![a-z])", rng.choice(ids))
    return [p.lower() for p in parts if len(p) > 1] if len(parts) >= 2 else None


if hasattr(E, "fts_hits"):                         # motor v3: variantes da construção da consulta
    MODES = {"exato+radical (predef.)": lambda q: [h[0] for h in E.fts_hits(conn, q, where, params, limit=20)],
             "só radical": lambda q: [h[0] for h in E.fts_hits(conn, q, where, params, limit=20, stem=True)],
             "sem radical": lambda q: [h[0] for h in E.fts_hits(conn, q, where, params, limit=20, stem=False)]}
else:                                              # motores v1–2: BM25, vetor hashing e a fusão predefinida
    MODES = {"só BM25": lambda q: [e for e, _ in E.fts_search(conn, q, where, params, limit=20)],
             "predefinido (BM25+hashing, RRF)": lambda q: [f["eid"] for f in E.hybrid_search(conn, q, where, params, limit=20)],
             "só hashing-256": lambda q: [e for e, _ in E.vector_search(conn, q, where, params, limit=20)]}


def run(name, make_query, targets):
    res, lat, n = collections.defaultdict(list), collections.defaultdict(list), 0
    for r in sample:
        q = make_query(r)
        if not q:
            continue
        n += 1
        tg = targets(r)
        for mode, fn in MODES.items():
            t0 = time.perf_counter()
            try:
                order = fn(q)
            except Exception:
                order = []
            lat[mode].append(time.perf_counter() - t0)
            res[mode].append(next((i for i, e in enumerate(order[:20], 1) if e in tg), None))
    print(f"\n[{name}] consultas={n}")
    for mode in MODES:
        rk, ls = res[mode], sorted(lat[mode])
        if not rk:
            continue
        print(f"  {mode:<32} hit@1={sum(1 for x in rk if x == 1) / len(rk):.3f}"
              f" hit@5={sum(1 for x in rk if x and x <= 5) / len(rk):.3f}"
              f" MRR@20={sum(1 / x for x in rk if x) / len(rk):.3f}"
              f"  p50={ls[len(ls) // 2] * 1000:5.0f} ms  p95={ls[int(len(ls) * .95)] * 1000:5.0f} ms")


by_head = collections.defaultdict(set)
for r in rows:
    h = heading(r)
    if h:
        by_head[(r["source"], h)].add(r["id"])
run("termos raros", lambda r: " ".join(keywords(r) or []) or None, lambda r: {r["id"]})
run("pergunta em PT (stopwords + 3 termos)",
    lambda r: (lambda k: f"como funciona o {k[0]} e onde está a {k[1]} para que serve {k[-1]}"
               if k and len(k) >= 2 else None)(keywords(r, 3)), lambda r: {r["id"]})
run("título da secção → qualquer segmento dela", heading, lambda r: by_head[(r["source"], heading(r))])
run("pedaços de identificador camelCase", lambda r: " ".join(camel_parts(r) or []) or None, lambda r: {r["id"]})
