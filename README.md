# Product Data & Engineering-BOM Governance
### 产品主数据与工程 BOM 数据治理

A governance toolkit for manufacturing product data: it builds a material
master and a multi-level engineering BOM, loads them into SQLite, and runs a
full governance pass — **coding rules, a data dictionary, six data-quality
rules, BOM structure validation, and engineering-change impact analysis** — with
a quality dashboard. The scenario is industrial automation (servo drives, PLCs,
inverters, motors, …).

**🔗 Live dashboard:** https://shuyanglovechocolate-ctrl.github.io/bom-data-governance/

> The core pipeline (generate → load → validate → analyse → report) uses the
> **Python standard library only, including `sqlite3`** — real SQL against a
> real relational store, no external dependency, and every figure reproduces
> bit-for-bit for a fixed seed. Streamlit / Excel are optional extras.
>
> The data is **synthetic and illustrative** — it does not represent any real
> company.

---

## Headline results (real run: 1,200 materials, `seed=42`)

| Metric | Value |
| --- | ---: |
| Material master records | **1,200** across **8** product families |
| BOM lines (multi-level, up to **6** levels) | **3,617** |
| Engineering change records | **50** |
| Quality rules | **6** |
| **Data-quality score** | **97.8%** |
| Total violations detected | 267 |
| BOM cycles / orphan materials | 36 / 70 |
| Avg finished goods affected per change | **29.1** (max **119**) |

**Violations by rule:** coding-rule 77, invalid-value 52, duplicate-code 47,
BOM cycle 36, missing-required-field 35, BOM referential-integrity 20.

Full breakdown: [`reports/data_quality_report.md`](reports/data_quality_report.md).

---

## The six data-quality rules

| Rule | Check |
| --- | --- |
| **R1 coding** | `material_code` follows `<FAMILY>-<TYPE>-<4-digit>` coding rule |
| **R2 missing** | required field is blank |
| **R3 duplicate** | `material_code` used by more than one record |
| **R4 referential integrity** | a BOM line references a material not in the master |
| **R5 BOM cycle** | the BOM graph contains a cycle (a part contains itself) |
| **R6 value** | out-of-range / out-of-vocabulary value (cost ≤ 0, bad UoM, …) |

Each rule rediscovers its violations from the data alone (it never reads which
rows were seeded as defective).

## What else it does

- **Data dictionary** — 18 governed master-data fields with types, required
  flags and controlled vocabularies ([`reports/data_dictionary.md`](reports/data_dictionary.md)).
- **BOM structure validation** — cycle detection, orphan detection, and
  multi-level depth on the *validated* (deduplicated, acyclic) view.
- **Engineering-change impact** — where-used (reverse BOM) traversal computes,
  for each ECR, how many assemblies and finished goods a change touches.

## Quickstart

```bash
git clone https://github.com/shuyanglovechocolate-ctrl/bom-data-governance
cd bom-data-governance

python -m src.pipeline --n 1200 --seed 42   # generate → SQLite → validate → analyse
python -m src.report                        # data dictionary + report + dashboard
python tests/test_governance.py             # 12 tests, no pytest required

# optional interactive console:
pip install streamlit && streamlit run app/streamlit_app.py
```

## Repository layout

```text
bom-data-governance/
├── src/
│   ├── schema.py     # 18 fields, controlled vocabularies, coding rule, data dictionary
│   ├── generate.py   # synthesise material master + multi-level BOM + change log (+ defects)
│   ├── db.py         # load into SQLite (stdlib), query helpers
│   ├── quality.py    # six data-quality rules (SQL + graph)
│   ├── bom.py        # BOM graph: cycles, where-used, explosion, acyclic view
│   ├── impact.py     # engineering-change impact (where-used on validated BOM)
│   ├── pipeline.py   # generate → load → validate → analyse → stats
│   └── report.py     # data dictionary + quality report + static dashboard
├── app/streamlit_app.py   # optional interactive console
├── data/                  # generated CSVs (material_master, bom_lines, eng_changes)
├── reports/               # data_dictionary.*, data_quality_report.md, stats.json
├── docs/index.html        # self-contained dashboard (GitHub Pages)
└── tests/test_governance.py
```
