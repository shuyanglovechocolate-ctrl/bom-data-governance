"""Load the synthetic data set into SQLite and expose query helpers.

Uses the standard-library ``sqlite3`` module, so the whole thing runs with no
third-party dependency while still being real SQL against a real relational
store — the substrate a product-data / PLM engineer actually works on.
"""

from __future__ import annotations

import sqlite3
from . import schema as S

BOM_FIELDS = ["parent_code", "child_code", "qty", "uom", "position", "ref_designator"]
CHANGE_FIELDS = ["ecr_id", "material_code", "change_type", "from_rev", "to_rev",
                 "effective_date", "reason", "status"]


def build_db(data: dict, db_path: str = ":memory:") -> sqlite3.Connection:
    """Create the schema and load ``data`` (from ``generate.generate_all``)."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    # material_master is intentionally NOT declared UNIQUE on material_code:
    # duplicate codes are one of the quality defects we must be able to store
    # and then detect, exactly as a real staging table would.
    cur.execute(f"CREATE TABLE material_master ({', '.join(f'{f} TEXT' for f in S.FIELDS)})")
    cur.execute(f"CREATE TABLE bom_lines ({', '.join(f'{f} TEXT' for f in BOM_FIELDS)})")
    cur.execute(f"CREATE TABLE eng_changes ({', '.join(f'{f} TEXT' for f in CHANGE_FIELDS)})")

    cur.executemany(
        f"INSERT INTO material_master VALUES ({', '.join('?' for _ in S.FIELDS)})",
        [tuple(str(m.get(f, "")) for f in S.FIELDS) for m in data["materials"]],
    )
    cur.executemany(
        f"INSERT INTO bom_lines VALUES ({', '.join('?' for _ in BOM_FIELDS)})",
        [tuple(str(e.get(f, "")) for f in BOM_FIELDS) for e in data["bom"]],
    )
    cur.executemany(
        f"INSERT INTO eng_changes VALUES ({', '.join('?' for _ in CHANGE_FIELDS)})",
        [tuple(str(c.get(f, "")) for f in CHANGE_FIELDS) for c in data["changes"]],
    )
    conn.commit()
    return conn


def counts(conn: sqlite3.Connection) -> dict:
    cur = conn.cursor()
    return {
        "materials": cur.execute("SELECT COUNT(*) FROM material_master").fetchone()[0],
        "bom_lines": cur.execute("SELECT COUNT(*) FROM bom_lines").fetchone()[0],
        "changes": cur.execute("SELECT COUNT(*) FROM eng_changes").fetchone()[0],
        "families": cur.execute(
            "SELECT COUNT(DISTINCT product_family) FROM material_master "
            "WHERE TRIM(product_family) <> ''").fetchone()[0],
    }


def by_family(conn: sqlite3.Connection) -> list[dict]:
    cur = conn.cursor()
    rows = cur.execute(
        "SELECT product_family AS fam, COUNT(*) AS n FROM material_master "
        "WHERE TRIM(product_family) <> '' "
        "GROUP BY product_family ORDER BY n DESC").fetchall()
    return [dict(r) for r in rows]
