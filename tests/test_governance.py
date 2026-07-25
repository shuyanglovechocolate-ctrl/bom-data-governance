"""Tests for the data-governance pipeline.

    python -m pytest -q         (or: python tests/test_governance.py)

Asserts that (1) each quality rule catches its defect, (2) BOM graph algorithms
are correct, and (3) a fixed seed reproduces the run exactly.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src import schema as S
from src import generate, db, quality, bom as B, impact
from src.pipeline import run


# --- coding rule -----------------------------------------------------------
def test_coding_rule():
    assert S.is_code_compliant("SV-FG-0001", "SV", "FG")
    assert not S.is_code_compliant("SV-FG-001", "SV", "FG")   # 3-digit seq
    assert not S.is_code_compliant("PL-FG-0001", "SV", "FG")  # wrong family
    assert not S.is_code_compliant("SV-SF-0001", "SV", "FG")  # wrong type


# --- generation ------------------------------------------------------------
def test_generation_deterministic():
    a = generate.generate_all(400, 7)
    b = generate.generate_all(400, 7)
    assert [m["material_code"] for m in a["materials"]] == \
           [m["material_code"] for m in b["materials"]]
    assert len(a["bom"]) == len(b["bom"])


def test_material_count_and_families():
    data = generate.generate_all(600, 1)
    assert len(data["materials"]) == 600
    # ignore blanks left by the injected 'missing required field' defect
    fams = {m["product_family"] for m in data["materials"] if m["product_family"]}
    assert fams == set(S.FAMILY_CODES)


# --- quality rules catch defects -------------------------------------------
def _conn(n=800, seed=3):
    return db.build_db(generate.generate_all(n, seed), ":memory:")


def test_every_rule_fires():
    conn = _conn()
    q = quality.run_quality(conn)
    # The generator injects each defect family, so every rule must find > 0.
    for rid, cnt in q["per_rule"].items():
        assert cnt > 0, f"rule {rid} found nothing"


def test_r3_duplicate_is_real():
    conn = _conn()
    dupes = quality.r3_duplicate(conn)
    for code in dupes:
        n = conn.execute("SELECT COUNT(*) FROM material_master WHERE material_code=?",
                         (code,)).fetchone()[0]
        assert n > 1


def test_r4_refint_points_outside_master():
    conn = _conn()
    master = {r[0] for r in conn.execute("SELECT material_code FROM material_master")}
    for key in quality.r4_refint(conn):
        # key form "line<rid>:<parent>-><child>"
        p, c = key.split(":", 1)[1].split("->")
        assert p not in master or c not in master


# --- BOM graph algorithms --------------------------------------------------
def test_cycle_detection():
    children = {"A": ["B"], "B": ["C"], "C": ["A"], "D": ["C"]}
    cycles = B.find_cycles(children)
    assert len(cycles) == 1
    assert set(cycles[0]) >= {"A", "B", "C"}


def test_acyclic_map_removes_cycles():
    children = {"A": ["B"], "B": ["A"]}
    dag = B.acyclic_child_map(children)
    assert not B.find_cycles(dag)


def test_where_used():
    parents = {"C": ["B"], "B": ["A"]}
    assert B.where_used(parents, "C") == {"A", "B"}


def test_analysis_graph_drops_duplicate_codes():
    conn = _conn()
    _children, valid = B.analysis_graph(conn)
    # every 'valid' code appears exactly once in the master
    for code in list(valid)[:50]:
        n = conn.execute("SELECT COUNT(*) FROM material_master WHERE material_code=?",
                         (code,)).fetchone()[0]
        assert n == 1


# --- impact ----------------------------------------------------------------
def test_impact_bounded():
    conn = _conn()
    total_fg = conn.execute(
        "SELECT COUNT(*) FROM material_master WHERE material_type='FG'").fetchone()[0]
    im = impact.analyse_changes(conn)
    assert im["n_changes"] == 50
    assert 0 <= im["max_affected_fg"] <= total_fg


# --- reproducibility --------------------------------------------------------
def test_pipeline_deterministic():
    a = run(600, 5)
    b = run(600, 5)
    assert a["quality"]["per_rule"] == b["quality"]["per_rule"]
    assert a["counts"] == b["counts"]


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in fns:
        try:
            fn()
            print(f"PASS {fn.__name__}")
        except AssertionError as e:
            failed += 1
            print(f"FAIL {fn.__name__}: {e}")
    print(f"\n{len(fns)-failed}/{len(fns)} passed")
    sys.exit(1 if failed else 0)
