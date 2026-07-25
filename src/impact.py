"""Engineering-change impact analysis.

For every engineering change request (ECR) on a component, walk the BOM upwards
(where-used) to find which finished goods are affected. This is the core value
a PLM/BOM system provides: before approving a change, know its blast radius.
"""

from __future__ import annotations

import sqlite3

from . import bom as B


def analyse_changes(conn: sqlite3.Connection) -> dict:
    # Change impact runs on cleaned, validated structure: unique valid codes
    # only (analysis_graph), then back-edges removed so a released BOM is
    # cycle-free before we reason about a change's blast radius.
    children, _valid = B.analysis_graph(conn)
    dag = B.acyclic_child_map(children)
    parents = B.invert(dag)
    fg = {r[0] for r in conn.execute(
        "SELECT material_code FROM material_master WHERE material_type = 'FG'")}

    rows = conn.execute(
        "SELECT ecr_id, material_code, change_type, status FROM eng_changes").fetchall()

    per_change = []
    total_affected_fg = 0
    for r in rows:
        ancestors = B.where_used(parents, r["material_code"])
        affected_fg = sorted(ancestors & fg)
        total_affected_fg += len(affected_fg)
        per_change.append({
            "ecr_id": r["ecr_id"],
            "material_code": r["material_code"],
            "change_type": r["change_type"],
            "status": r["status"],
            "affected_assemblies": len(ancestors),
            "affected_finished_goods": len(affected_fg),
        })

    per_change.sort(key=lambda d: -d["affected_finished_goods"])
    n = len(per_change) or 1
    return {
        "changes": per_change,
        "n_changes": len(per_change),
        "avg_affected_fg": round(total_affected_fg / n, 2),
        "max_affected_fg": max((c["affected_finished_goods"] for c in per_change), default=0),
        "high_impact": [c for c in per_change if c["affected_finished_goods"] >= 3],
    }
