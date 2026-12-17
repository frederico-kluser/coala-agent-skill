#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
retrieval-bench.py — bancada de recuperação por ITEM CONHECIDO sobre uma base CoALA real.

Mede se a busca encontra um registo a partir de termos do próprio registo, em quatro formas de consulta
(termos raros · pergunta em PT com stopwords · título da secção · pedaços de um identificador camelCase),
com semente fixa. Serve para comparar motores/variantes na MESMA base — foi assim que se mediu que o canal
vetorial hashing-256 das v1–2 degradava o BM25 (references/pesquisa-2026-10.md).

Usa uma CÓPIA (motores antigos migram a base em disco). O motor atual trabalha em memória:
    python3 -c "import sqlite3,sys; s=sqlite3.connect(sys.argv[1]); d=sqlite3.connect(sys.argv[2]); s.backup(d)" \
        <projeto>/.agents/<skill>/memory/coala.sqlite /caminho/copia.sqlite
    python3 scripts/dev/retrieval-bench.py scripts/coala.py /caminho/copia.sqlite [N=200]

Limite: as consultas são léxicas por construção (favorecem o BM25); não mede paráfrases.
"""
import argparse
import collections
import json
from pathlib import Path
import importlib.util
import random
import re
import sys
import time

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("engine")
parser.add_argument("db")
parser.add_argument("n", nargs="?", type=int, default=200)
parser.add_argument("--seed", type=int, default=7)
mode = parser.add_mutually_exclusive_group()
mode.add_argument("--save", type=Path, help="guarda consultas e alvos num ficheiro local")
mode.add_argument("--replay", type=Path, help="reutiliza a mesma lista sobre uma cópia da mesma base")
args = parser.parse_args()
eng_path, db, N = args.engine, args.db, args.n
if N < 0 or not Path(db).is_file():
    parser.error("Erro: base ausente ou amostra negativa — Solução: indica uma cópia válida e N >= 0")
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("eng", eng_path)
E = importlib.util.module_from_spec(spec)
spec.loader.exec_module(E)
if hasattr(E, "open_scratch_copy"):
    conn, backend = E.open_scratch_copy(db)
else:
    conn, path, backend = E.connect_path(db)
where, params = E.build_filter()
rows = conn.execute("SELECT e.id, e.content, e.source FROM memory_entries e WHERE 1=1" + where + " ORDER BY e.id", params).fetchall()
print(f"motor v{E.ENGINE_VERSION} · {db.split('/')[-1]} · {len(rows)} registos ativos · {backend}")


def tok(s):
    return re.findall(r"[0-9A-Za-zÀ-ÿ]+", s.lower())


df = collections.Counter()
for r in rows:
    df.update(set(tok(r["content"])))
rng = random.Random(args.seed)
sample = rng.sample(rows, min(N, len(rows)))


def keywords(r, k=4):
    ts = [t for t in set(tok(r["content"])) if len(t) >= 4 and 2 <= df[t] <= max(3, len(rows) // 50) and not t.isdigit()]
    if len(ts) < 2:
        return None
    ts.sort(key=lambda t: (df[t], t))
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


cases = collections.defaultdict(list)
if args.replay:
    cases = json.loads(args.replay.read_text(encoding="utf-8"))
    active = {r["id"] for r in rows}
    if any(not targets or not set(targets) <= active for group in cases.values() for _, targets in group):
        parser.error("Erro: alvos ausentes — Solução: usa uma cópia da mesma fotografia da base")


def run(name, make_query, targets):
    if not args.replay:
        for row in sample:
            query = make_query(row)
            if query:
                cases[name].append([query, sorted(targets(row))])
    print(f"\n[{name}] consultas={len(cases[name])}")
    for mode, fn in MODES.items():
        rk, lat, recalls, errors, empty = [], [], [], 0, 0
        for query, targets_ in cases[name]:
            target = set(targets_)
            t0 = time.perf_counter()
            try:
                order = fn(query)
            except Exception as exc:
                errors += 1
                if errors == 1:
                    print(f"Erro: {type(exc).__name__} na busca — Solução: confere o motor e a base",
                          file=sys.stderr)
                continue
            lat.append(time.perf_counter() - t0)
            empty += int(not order)
            rk.append(next((i for i, e in enumerate(order[:20], 1) if e in target), None))
            recalls.append(len(target.intersection(order[:5])) / len(target))
        lat.sort()
        summary = f"  {mode:<32} válidas={len(rk)} erros={errors} vazias={empty}"
        if rk:
            summary += (f" hit@1={rk.count(1) / len(rk):.3f}"
                        f" hit@5={sum(1 for x in rk if x and x <= 5) / len(rk):.3f}"
                        f" recall@5={sum(recalls) / len(rk):.3f}"
                        f" MRR@20={sum(1 / x for x in rk if x) / len(rk):.3f}"
                        f" p50={lat[len(lat) // 2] * 1000:.2f} ms p95={lat[int(len(lat) * .95)] * 1000:.2f} ms")
        print(summary)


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

conn.close()
if args.save:
    with args.save.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(cases, f, ensure_ascii=False, sort_keys=True, indent=2)
        f.write("\n")
