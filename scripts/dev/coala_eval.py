"""Compara execuções pareadas, sem executar agentes ou abrir a memória."""
import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import random
import statistics
import sys


def score(pairs):
    n = len(pairs)
    wins = sum(b["resolved"] and not a["resolved"] for a, b in pairs)
    losses = sum(a["resolved"] and not b["resolved"] for a, b in pairs)
    report = dict(pairs=n, rescues=wins, losses=losses, ties=n - wins - losses,
                  gain_pp=100 * (wins - losses) / n)
    for i, label in enumerate(("base", "candidate")):
        rows = [pair[i] for pair in pairs]
        solved = sum(r["resolved"] for r in rows)
        cost = math.fsum(r["cost"] for r in rows)
        arm = dict(resolved=solved, rate=solved / n, total_cost=cost,
                   cost_per_solution=cost / solved if solved else None)
        for key in ("recall_ms", "task_ms"):
            times = sorted(r[key] for r in rows if key in r)
            if times:
                arm[key] = dict(n=len(times), p50=statistics.median(times),
                                p95=times[math.ceil(len(times) * .95) - 1])
        for key in ("delivered", "used"):
            values = [r[key] for r in rows if key in r]
            if values:
                arm[key] = dict(n=len(values), count=sum(values))
        report[label] = arm
    return report


def compare(rows, base, candidate):
    if not base or not candidate or base == candidate:
        raise ValueError("indica dois braços diferentes")
    grouped, systems = defaultdict(dict), set()
    seeds = defaultdict(set)
    for i, row in enumerate(rows, 1):
        names = ("repo", "task", "commit", "agent", "model", "arm")
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip() for k in names):
            raise ValueError(f"linha {i}: identificadores ausentes ou inválidos")
        if row["arm"] not in (base, candidate):
            continue
        if type(row.get("seed")) is not int or type(row.get("resolved")) is not bool:
            raise ValueError(f"linha {i}: seed deve ser inteiro e resolved deve ser booleano")
        for k in ("cost", "recall_ms", "task_ms"):
            if k == "cost" or k in row:
                v = row.get(k)
                if type(v) not in (float, int) or not math.isfinite(v) or v < 0:
                    raise ValueError(f"linha {i}: {k} deve ser um número finito não negativo")
        for k in ("delivered", "used"):
            if k in row and type(row[k]) is not bool:
                raise ValueError(f"linha {i}: {k} deve ser booleano")
        systems.add((row["agent"], row["model"]))
        key = row["repo"], row["task"], row["commit"], row["seed"]
        if row["arm"] in grouped[key]:
            raise ValueError(f"linha {i}: execução duplicada")
        grouped[key][row["arm"]] = row
        seeds[key[:3]].add(row["seed"])
    if len(systems) != 1 or not grouped:
        raise ValueError("usa um único agente e modelo, com pelo menos um par")
    if any(len(v) != 2 for v in grouped.values()):
        raise ValueError("par incompleto")
    if len({len(v) for v in seeds.values()}) != 1:
        raise ValueError("usa o mesmo número de sementes por tarefa")
    repos = defaultdict(list)
    for key, arms in sorted(grouped.items()):
        repos[key[0]].append((arms[base], arms[candidate]))
    reports = {k: score(v) for k, v in repos.items()}
    overall = score([pair for pairs in repos.values() for pair in pairs])
    interval = None
    if len(repos) > 1:
        rng = random.Random(7)
        groups = [(s["rescues"] - s["losses"], s["pairs"]) for s in reports.values()]
        sample = []
        for _ in range(10000):
            changes, counts = zip(*rng.choices(groups, k=len(groups)))
            sample.append(100 * sum(changes) / sum(counts))
        sample.sort()
        interval = [sample[249], sample[9749]]
    return dict(base=base, candidate=candidate, overall=overall, repositories=reports,
                gain_pp_95pct_cluster_bootstrap=interval)


def demo():
    for repo, success in (("demo-api", True), ("demo-ui", False)):
        for arm in ("v3", "v4"):
            yield dict(repo=repo, task="example", commit="demo", agent="demo", model="simulated", seed=1,
                       arm=arm, resolved=success or arm == "v4", cost=.12 if arm == "v3" else .10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    p = sub.add_parser("compare")
    p.add_argument("file", type=Path)
    p.add_argument("--base", default="v3")
    p.add_argument("--candidate", default="v4")
    args = parser.parse_args()
    try:
        if args.command == "demo":
            report = dict(simulated=True, **compare(demo(), "v3", "v4"))
        else:
            with args.file.open(encoding="utf8") as f:
                report = compare((json.loads(line) for line in f if line.strip()), args.base, args.candidate)
        print(json.dumps(report, indent=2, allow_nan=False))
        return 0
    except (OSError, ValueError, OverflowError) as exc:
        print(f"Erro: {exc} — Solução: confere os pares e as unidades do ficheiro JSONL", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
