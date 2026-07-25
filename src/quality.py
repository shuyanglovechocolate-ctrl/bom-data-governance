"""Data-quality engine: six rules, each rediscovering violations from the data.

Rules (closed set):
  R1 coding      -- material_code violates <FAMILY>-<TYPE>-<4-digit> coding rule
  R2 missing     -- a required field is blank
  R3 duplicate   -- material_code used by more than one record
  R4 refint      -- a BOM line references a material not in the master
  R5 cycle       -- the BOM contains a cycle
  R6 value       -- an out-of-range / out-of-vocabulary value

Each rule returns the offending keys, so the engine can report both per-rule
counts and the number of distinct flagged rows (a row may break several rules).
"""

from __future__ import annotations

import sqlite3

from . import schema as S
from . import bom as B

RULE_LABEL = {
    "R1_coding": "Coding-rule violation",
    "R2_missing": "Missing required field",
    "R3_duplicate": "Duplicate material code",
    "R4_refint": "BOM referential integrity",
    "R5_cycle": "BOM cycle",
    "R6_value": "Invalid value",
}


def r1_coding(conn) -> list[str]:
    bad = []
    for r in conn.execute("SELECT material_code, product_family, material_type FROM material_master"):
        if not S.is_code_compliant(r["material_code"], r["product_family"], r["material_type"]):
            bad.append(r["material_code"])
    return bad


def r2_missing(conn) -> list[str]:
    cond = " OR ".join(f"TRIM(COALESCE({f},'')) = ''" for f in S.REQUIRED_FIELDS)
    rows = conn.execute(
        f"SELECT rowid, material_code FROM material_master WHERE {cond}").fetchall()
    return [f"row{r['rowid']}:{r['material_code']}" for r in rows]


def r3_duplicate(conn) -> list[str]:
    rows = conn.execute(
        "SELECT material_code FROM material_master "
        "WHERE TRIM(material_code) <> '' "
        "GROUP BY material_code HAVING COUNT(*) > 1").fetchall()
    return [r["material_code"] for r in rows]


def r4_refint(conn) -> list[str]:
    rows = conn.execute("""
        SELECT b.rowid AS rid, b.parent_code AS p, b.child_code AS c FROM bom_lines b
        WHERE b.child_code NOT IN (SELECT material_code FROM material_master)
           OR b.parent_code NOT IN (SELECT material_code FROM material_master)
    """).fetchall()
    return [f"line{r['rid']}:{r['p']}->{r['c']}" for r in rows]


def r5_cycle(conn) -> list[str]:
    children, _parents, _master = B.load_graph(conn)
    return ["->".join(cyc) for cyc in B.find_cycles(children)]


def r6_value(conn) -> list[str]:
    uom_list = ",".join(f"'{u}'" for u in S.UOMS)
    rows = conn.execute(f"""
        SELECT rowid, material_code FROM material_master
        WHERE CAST(unit_cost AS REAL) <= 0
           OR CAST(lead_time_days AS INTEGER) < 0
           OR CAST(safety_stock AS INTEGER) < 0
           OR uom NOT IN ({uom_list})
    """).fetchall()
    return [f"row{r['rowid']}:{r['material_code']}" for r in rows]


RULES = {
    "R1_coding": r1_coding,
    "R2_missing": r2_missing,
    "R3_duplicate": r3_duplicate,
    "R4_refint": r4_refint,
    "R5_cycle": r5_cycle,
    "R6_value": r6_value,
}


def run_quality(conn: sqlite3.Connection) -> dict:
    """Run every rule; return counts, examples and an overall quality score."""
    total_materials = conn.execute("SELECT COUNT(*) FROM material_master").fetchone()[0]
    total_bom = conn.execute("SELECT COUNT(*) FROM bom_lines").fetchone()[0]

    results = {rid: fn(conn) for rid, fn in RULES.items()}
    per_rule = {rid: len(keys) for rid, keys in results.items()}
    examples = {rid: (keys[0] if keys else None) for rid, keys in results.items()}
    total_violations = sum(per_rule.values())

    # A simple, transparent score: share of checks (over the two populations the
    # rules apply to) that pass. Bounded to [0, 1].
    denom = total_materials * 4 + total_bom * 2  # R1/R2/R3/R6 on masters, R4/R5 on BOM
    score = max(0.0, 1 - total_violations / denom) if denom else 1.0

    return {
        "per_rule": per_rule,
        "examples": examples,
        "total_violations": total_violations,
        "quality_score": round(score, 4),
        "labels": RULE_LABEL,
    }
