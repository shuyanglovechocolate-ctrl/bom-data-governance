"""End-to-end governance run: generate -> load -> validate -> analyse -> stats.

    python -m src.pipeline --n 1200 --seed 42

Writes CSVs and a SQLite DB under data/, and a stats.json under reports/.
Every figure is computed from this run and reproduces exactly for a fixed seed.
"""

from __future__ import annotations

import argparse
import json
import os

from . import generate, db, quality, impact, bom as B

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "governance.db")
STATS_PATH = os.path.join(ROOT, "reports", "stats.json")


def run(n_materials: int = 1200, seed: int = 42) -> dict:
    data = generate.generate_all(n_materials, seed)
    generate.write_csvs(data, DATA_DIR)

    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = db.build_db(data, DB_PATH)

    base = db.counts(conn)
    qual = quality.run_quality(conn)
    imp = impact.analyse_changes(conn)

    children, parents, master = B.load_graph(conn)
    clean_children, _valid = B.analysis_graph(conn)   # unique valid codes only
    dag = B.acyclic_child_map(clean_children)          # + back-edges removed
    structure = {
        "cycles": len(B.find_cycles(children)),        # detected on the RAW graph
        "orphans": len(B.orphans(children, parents, master)),
        "max_bom_levels": _max_levels(dag, conn),      # depth on the validated view
    }

    stats = {
        "config": {"n_materials": n_materials, "seed": seed},
        "counts": base,
        "by_family": db.by_family(conn),
        "quality": qual,
        "structure": structure,
        "impact": {
            "n_changes": imp["n_changes"],
            "avg_affected_fg": imp["avg_affected_fg"],
            "max_affected_fg": imp["max_affected_fg"],
            "high_impact_changes": len(imp["high_impact"]),
            "top_changes": imp["changes"][:8],
        },
    }

    os.makedirs(os.path.dirname(STATS_PATH), exist_ok=True)
    with open(STATS_PATH, "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)
    conn.close()
    return stats


def _max_levels(children, conn) -> int:
    """Deepest finished-good explosion depth (guards against cyclic BOM)."""
    fg = [r[0] for r in conn.execute(
        "SELECT material_code FROM material_master WHERE material_type='FG'")]

    def depth(node, seen, d=0):
        if d > 20 or node in seen:
            return d
        seen = seen | {node}
        kids = children.get(node, [])
        return max((depth(c, seen, d + 1) for c in kids), default=d)

    return max((depth(f, set()) for f in fg), default=0)


def main() -> None:
    ap = argparse.ArgumentParser(description="Product master-data & BOM governance")
    ap.add_argument("--n", type=int, default=1200, help="number of materials")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    s = run(args.n, args.seed)
    c, q = s["counts"], s["quality"]
    print(f"materials      : {c['materials']:,}")
    print(f"bom lines      : {c['bom_lines']:,}")
    print(f"eng changes    : {c['changes']}")
    print(f"quality score  : {q['quality_score']:.1%}")
    print(f"violations     : {q['total_violations']} across {len(q['per_rule'])} rules")
    for rid, n in sorted(q["per_rule"].items(), key=lambda kv: -kv[1]):
        print(f"  {q['labels'][rid]:28s} {n}")
    print(f"structure      : {s['structure']}")
    print(f"change impact  : avg {s['impact']['avg_affected_fg']} FG, "
          f"max {s['impact']['max_affected_fg']} FG")


if __name__ == "__main__":
    main()
