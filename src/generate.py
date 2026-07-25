"""Synthesise a governed product-data set: material master + BOM + change log.

Everything is driven by one seeded RNG so a given seed reproduces the exact
data set (and therefore the exact quality numbers). Clean data is generated
first; then a *controlled* number of defects is injected across the six quality
rules, because a data-governance demo is only meaningful if there are real
violations for the quality engine to catch. The quality engine never reads
which rows were mutated — it rediscovers every violation from the data alone.

The data is synthetic and illustrative; it does not represent any real company.
"""

from __future__ import annotations

import csv
import os
import random
from datetime import date, timedelta

from . import schema as S

# Proportions of each material type (must sum to 1.0).
TYPE_MIX = {"FG": 0.15, "SF": 0.25, "RM": 0.30, "PU": 0.30}

# How many defects to inject per quality rule. Explicit so the anomaly total is
# deterministic and the distribution is known up front.
DEFECT_PLAN = {
    "R1_coding": 40,      # material_code violates the coding rule
    "R2_missing": 35,     # a required field is blank
    "R3_duplicate": 25,   # duplicated material_code
    "R6_value": 45,       # invalid value (cost<=0, negative days, bad uom, ...)
    "R4_refint": 20,      # BOM line references a non-existent material
    "R5_cycle": 15,       # BOM cycle (a part contains an ancestor of itself)
}

_BASE_DATE = date(2022, 1, 1)


def _rand_date(rng: random.Random, start_offset=0, span=1000) -> str:
    return (_BASE_DATE + timedelta(days=start_offset + rng.randint(0, span))).isoformat()


def _make_material(rng, fam, typ, seq) -> dict:
    code = f"{fam}-{typ}-{seq:04d}"
    spec = rng.choice(["400W", "750W", "1.5kW", "3kW", "M8", "M12", "24V", "48V",
                       "IP65", "2m", "5m", "A4", "7inch", "10inch"])
    created = _rand_date(rng, 0, 700)
    cost = {"FG": (200, 4000), "SF": (50, 800), "RM": (2, 60), "PU": (5, 300)}[typ]
    return {
        "material_code": code,
        "material_name": f"{S.FAMILY_LABEL[fam]} {S.TYPE_LABEL[typ]} {spec}",
        "product_family": fam,
        "material_type": typ,
        "uom": rng.choice(S.UOMS),
        "spec": spec,
        "status": rng.choices(S.STATUSES, weights=[0.8, 0.12, 0.08])[0],
        "unit_cost": round(rng.uniform(*cost), 2),
        "lead_time_days": rng.choice([3, 7, 14, 21, 30, 45, 60]),
        "supplier_code": (f"SUP-{rng.randint(100, 399)}" if typ in ("RM", "PU") else ""),
        "weight_kg": round(rng.uniform(0.01, 25.0), 3),
        "revision": rng.choice(S.REVISIONS),
        "safety_stock": rng.choice([0, 10, 20, 50, 100, 200]),
        "created_date": created,
        "last_changed_date": _rand_date(rng, 700, 300),
        "drawing_no": f"DWG-{rng.randint(10000, 99999)}",
        "lifecycle": rng.choices(S.LIFECYCLES, weights=[0.2, 0.65, 0.15])[0],
        "plant_code": rng.choice(S.PLANTS),
    }


def _generate_materials(rng, n) -> list[dict]:
    counts = {t: int(round(n * f)) for t, f in TYPE_MIX.items()}
    counts["PU"] += n - sum(counts.values())  # absorb rounding
    seqs = {(f, t): 0 for f in S.FAMILY_CODES for t in S.TYPE_CODES}
    mats = []
    for typ, cnt in counts.items():
        for _ in range(cnt):
            fam = rng.choice(S.FAMILY_CODES)
            seqs[(fam, typ)] += 1
            mats.append(_make_material(rng, fam, typ, seqs[(fam, typ)]))
    rng.shuffle(mats)
    return mats


def _generate_bom(rng, mats) -> list[dict]:
    """Multi-level acyclic BOM with three sub-assembly tiers.

    Structure:  FG -> SF(t1) -> SF(t2) -> SF(t3) -> {RM, PU}, with RM/PU also
    hanging directly off higher tiers. Semi-finished parts are split into three
    fixed tiers and a tier may only consume a strictly deeper tier, so the graph
    is acyclic by construction and bounded to ~5 realistic BOM levels.
    """
    by_type = {t: [m["material_code"] for m in mats if m["material_type"] == t]
               for t in S.TYPE_CODES}
    uom_of = {m["material_code"]: m["uom"] for m in mats}
    sf = by_type["SF"]
    third = max(1, len(sf) // 3)
    t1, t2, t3 = sf[:third], sf[third:2 * third], sf[2 * third:]  # tiers, shallow->deep
    rm_pu = by_type["RM"] + by_type["PU"]
    edges = []

    def emit(parent, children):
        for pos, child in enumerate(children, start=1):
            edges.append({
                "parent_code": parent, "child_code": child,
                "qty": rng.randint(1, 10), "uom": uom_of.get(child, "PCS"),
                "position": pos * 10, "ref_designator": f"{child[:2]}{pos:02d}",
            })

    def sample(pool, lo, hi):
        return rng.sample(pool, min(rng.randint(lo, hi), len(pool))) if pool else []

    for fg in by_type["FG"]:                       # level 0
        emit(fg, sample(t1, 5, 8) + sample(by_type["PU"], 3, 5))
    for s in t1:                                   # level 1 -> t2 + components
        emit(s, sample(t2, 2, 3) + sample(rm_pu, 3, 5))
    for s in t2:                                   # level 2 -> t3 + components
        emit(s, sample(t3, 1, 2) + sample(rm_pu, 3, 5))
    for s in t3:                                   # level 3 -> components only
        emit(s, sample(rm_pu, 4, 7))
    return edges


def _generate_changes(rng, mats, k=50) -> list[dict]:
    components = [m for m in mats if m["material_type"] in ("SF", "RM", "PU")]
    rows = []
    for i in range(1, k + 1):
        m = rng.choice(components)
        frm = m["revision"]
        to = S.REVISIONS[min(S.REVISIONS.index(frm) + 1, len(S.REVISIONS) - 1)]
        rows.append({
            "ecr_id": f"ECR-{i:04d}",
            "material_code": m["material_code"],
            "change_type": rng.choice(["Spec Update", "Cost Update",
                                       "Supplier Change", "Obsolete"]),
            "from_rev": frm,
            "to_rev": to,
            "effective_date": _rand_date(rng, 800, 200),
            "reason": rng.choice(["Quality improvement", "Cost down",
                                  "Supplier EOL", "Design change", "Compliance"]),
            "status": rng.choices(["Approved", "Pending", "Rejected"],
                                  weights=[0.7, 0.2, 0.1])[0],
        })
    return rows


# --- defect injection -------------------------------------------------------
def _inject_master_defects(rng, mats):
    idxs = list(range(len(mats)))

    def sample(k):
        return rng.sample(idxs, k)

    # R1 coding-rule violations: corrupt the code prefix / sequence.
    for i in sample(DEFECT_PLAN["R1_coding"]):
        m = mats[i]
        mode = rng.choice(["wrong_family", "wrong_type", "short_seq"])
        fam, typ = m["product_family"], m["material_type"]
        if mode == "wrong_family":
            bad = rng.choice([f for f in S.FAMILY_CODES if f != fam])
            m["material_code"] = m["material_code"].replace(f"{fam}-", f"{bad}-", 1)
        elif mode == "wrong_type":
            bad = rng.choice([t for t in S.TYPE_CODES if t != typ])
            m["material_code"] = m["material_code"].replace(f"-{typ}-", f"-{bad}-", 1)
        else:
            m["material_code"] = m["material_code"][:-1]  # 3-digit seq

    # R2 missing required field.
    for i in sample(DEFECT_PLAN["R2_missing"]):
        field = rng.choice(S.REQUIRED_FIELDS[1:])  # keep code for identification
        mats[i][field] = ""

    # R3 duplicate material_code.
    donors = sample(DEFECT_PLAN["R3_duplicate"])
    for i in donors:
        j = rng.choice([x for x in idxs if x != i])
        mats[i]["material_code"] = mats[j]["material_code"]

    # R6 invalid value.
    for i in sample(DEFECT_PLAN["R6_value"]):
        mode = rng.choice(["cost", "lead", "uom", "safety"])
        if mode == "cost":
            mats[i]["unit_cost"] = 0.0
        elif mode == "lead":
            mats[i]["lead_time_days"] = -rng.randint(1, 10)
        elif mode == "uom":
            mats[i]["uom"] = rng.choice(["EA", "BOX", "??"])  # not in UOMS
        else:
            mats[i]["safety_stock"] = -rng.randint(1, 50)


def _inject_bom_defects(rng, mats, edges):
    codes = [m["material_code"] for m in mats]
    by_type = {t: [m["material_code"] for m in mats if m["material_type"] == t]
               for t in S.TYPE_CODES}

    # R4 referential integrity: point a child at a non-existent code.
    for _ in range(DEFECT_PLAN["R4_refint"]):
        parent = rng.choice(by_type["FG"] + by_type["SF"])
        edges.append({
            "parent_code": parent,
            "child_code": f"XX-ZZ-{rng.randint(1000, 9999)}",  # not in master
            "qty": rng.randint(1, 5), "uom": "PCS", "position": 999,
            "ref_designator": "BAD",
        })

    # R5 cycle: turn an existing SF->SF edge into a tight local 2-cycle by
    # adding its reverse. Keeping cycles local (2 nodes) avoids creating giant
    # strongly-connected components that would distort where-used analysis,
    # while still being a genuine, detectable BOM loop.
    sf_set = set(by_type["SF"])
    sf_edges = [(e["parent_code"], e["child_code"]) for e in edges
                if e["parent_code"] in sf_set and e["child_code"] in sf_set]
    picked = rng.sample(sf_edges, min(DEFECT_PLAN["R5_cycle"], len(sf_edges)))
    for parent, child in picked:
        edges.append({
            "parent_code": child, "child_code": parent,  # reverse edge -> 2-cycle
            "qty": 1, "uom": "PCS", "position": 990, "ref_designator": "CYC",
        })


def generate_all(n_materials: int = 1200, seed: int = 42) -> dict:
    rng = random.Random(seed)
    mats = _generate_materials(rng, n_materials)
    # Inject master-data defects BEFORE building the BOM so that referential
    # integrity violations reflect only the bad edges we inject on purpose,
    # not an incidental cascade from renumbering parts after the fact.
    _inject_master_defects(rng, mats)
    edges = _generate_bom(rng, mats)
    changes = _generate_changes(rng, mats)
    _inject_bom_defects(rng, mats, edges)
    return {"materials": mats, "bom": edges, "changes": changes}


def _write_csv(path, rows, fields):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def write_csvs(data: dict, out_dir: str) -> None:
    os.makedirs(out_dir, exist_ok=True)
    _write_csv(os.path.join(out_dir, "material_master.csv"), data["materials"], S.FIELDS)
    _write_csv(os.path.join(out_dir, "bom_lines.csv"), data["bom"],
               ["parent_code", "child_code", "qty", "uom", "position", "ref_designator"])
    _write_csv(os.path.join(out_dir, "eng_changes.csv"), data["changes"],
               ["ecr_id", "material_code", "change_type", "from_rev", "to_rev",
                "effective_date", "reason", "status"])
