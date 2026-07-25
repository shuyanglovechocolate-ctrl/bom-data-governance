"""BOM graph operations: cycle detection, where-used, explosion, orphans.

A BOM is a directed graph parent -> child. These are the structural checks a
PLM system runs before releasing a bill of materials: it must be acyclic (a
part cannot contain itself), every referenced part must exist, and engineers
need where-used (reverse) and explosion (forward) traversals to reason about
changes.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict


def load_graph(conn: sqlite3.Connection):
    """Return (children, parents, all_codes) adjacency maps from bom_lines."""
    children: dict[str, list[str]] = defaultdict(list)
    parents: dict[str, list[str]] = defaultdict(list)
    cur = conn.cursor()
    for parent, child in cur.execute("SELECT parent_code, child_code FROM bom_lines"):
        children[parent].append(child)
        parents[child].append(parent)
    master = {r[0] for r in cur.execute("SELECT material_code FROM material_master")}
    return children, parents, master


def find_cycles(children: dict[str, list[str]]) -> list[list[str]]:
    """Return a list of cycles (each a list of nodes) via DFS with a rec-stack.

    Classic white/grey/black colouring: a grey node reached again closes a
    cycle. One representative cycle is recorded per back-edge.
    """
    WHITE, GREY, BLACK = 0, 1, 2
    color: dict[str, int] = defaultdict(int)
    stack: list[str] = []
    cycles: list[list[str]] = []
    seen_keys: set[tuple] = set()

    def dfs(node: str):
        color[node] = GREY
        stack.append(node)
        for nxt in children.get(node, []):
            if color[nxt] == GREY:  # back-edge -> cycle
                i = stack.index(nxt)
                cyc = stack[i:] + [nxt]
                key = tuple(sorted(set(cyc)))
                if key not in seen_keys:
                    seen_keys.add(key)
                    cycles.append(cyc)
            elif color[nxt] == WHITE:
                dfs(nxt)
        stack.pop()
        color[node] = BLACK

    for n in list(children.keys()):
        if color[n] == WHITE:
            dfs(n)
    return cycles


def analysis_graph(conn: sqlite3.Connection):
    """Children map built only from unique, valid master codes.

    Structural analysis (depth, where-used, change impact) is run on cleaned
    data: rows with duplicated or missing codes are master-data defects (flagged
    separately by the quality engine) that would otherwise alias two different
    parts onto one node and corrupt the graph. Excluding them here is the real
    'clean, then analyse' workflow. Returns (children, valid_codes).
    """
    cur = conn.cursor()
    valid = {row[0] for row in cur.execute(
        "SELECT material_code FROM material_master "
        "WHERE TRIM(material_code) <> '' "
        "GROUP BY material_code HAVING COUNT(*) = 1")}
    from collections import defaultdict as _dd
    children: dict[str, list[str]] = _dd(list)
    for parent, child in cur.execute("SELECT parent_code, child_code FROM bom_lines"):
        if parent in valid and child in valid:
            children[parent].append(child)
    return children, valid


def acyclic_child_map(children: dict[str, list[str]]) -> dict[str, list[str]]:
    """Return a DAG view of ``children`` with cycle-closing back-edges removed.

    Standard DFS: an edge into a GREY (on-stack) node is a back-edge and is
    dropped. This is the 'validated BOM' that structural depth and change-impact
    analysis run on — in practice a released BOM must be acyclic, so cycles
    (flagged separately by the quality engine) are excluded here.
    """
    from collections import defaultdict as _dd
    WHITE, GREY, BLACK = 0, 1, 2
    color: dict[str, int] = _dd(int)
    out: dict[str, list[str]] = _dd(list)

    def dfs(u: str):
        color[u] = GREY
        for v in children.get(u, []):
            if color[v] == GREY:
                continue  # back-edge -> drop
            out[u].append(v)
            if color[v] == WHITE:
                dfs(v)
        color[u] = BLACK

    for n in list(children.keys()):
        if color[n] == WHITE:
            dfs(n)
    return out


def invert(children: dict[str, list[str]]) -> dict[str, list[str]]:
    """Build a parents map from a children map."""
    from collections import defaultdict as _dd
    parents: dict[str, list[str]] = _dd(list)
    for u, vs in children.items():
        for v in vs:
            parents[v].append(u)
    return parents


def where_used(parents: dict[str, list[str]], code: str, max_depth: int = 20) -> set[str]:
    """All ancestors (direct and indirect) that consume ``code``.

    This is the reverse traversal that answers "if I change this component,
    which assemblies are affected?". Depth-bounded so a (defective) cyclic BOM
    cannot loop forever.
    """
    seen: set[str] = set()
    frontier = list(parents.get(code, []))
    depth = 0
    while frontier and depth < max_depth:
        nxt: list[str] = []
        for p in frontier:
            if p not in seen:
                seen.add(p)
                nxt.extend(parents.get(p, []))
        frontier = nxt
        depth += 1
    return seen


def explode(children: dict[str, list[str]], code: str, max_depth: int = 20) -> int:
    """Count all components below ``code`` (multi-level forward explosion)."""
    seen: set[str] = set()
    frontier = list(children.get(code, []))
    depth = 0
    while frontier and depth < max_depth:
        nxt: list[str] = []
        for c in frontier:
            if c not in seen:
                seen.add(c)
                nxt.extend(children.get(c, []))
        frontier = nxt
        depth += 1
    return len(seen)


def orphans(children, parents, master: set[str]) -> list[str]:
    """Materials that are neither used in any BOM nor act as a parent.

    (Top-level finished goods are parents, so they are not orphans; a truly
    orphaned master record is one nothing points to and which points to
    nothing — dead catalogue data.)
    """
    used = set(parents.keys()) | set(children.keys())
    return sorted(m for m in master if m not in used)
