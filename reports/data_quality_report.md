# Product Data Governance — Quality Report

*Real run — 1200 materials, seed=42. Reproduce with* `python -m src.pipeline --n 1200 --seed 42`.

## Inventory

- Materials: **1,200** across **8** product families
- BOM lines: **3,617**
- Engineering changes: **50**
- **Data quality score: 97.8%** (267 violations across 6 rules)

## Quality violations by rule

| Rule | Description | Violations |
| --- | --- | ---: |
| R1_coding | Coding-rule violation | 77 |
| R6_value | Invalid value | 52 |
| R3_duplicate | Duplicate material code | 47 |
| R5_cycle | BOM cycle | 36 |
| R2_missing | Missing required field | 35 |
| R4_refint | BOM referential integrity | 20 |

## BOM structure

- Cycles detected: **36**
- Orphan materials (unused, no components): **70**
- Max BOM levels (validated view): **6**

## Engineering-change impact

- Avg finished goods affected per change: **29.14**
- Max finished goods affected by one change: **119**
- High-impact changes (>=3 finished goods): **38**

| ECR | Material | Change | Affected FG |
| --- | --- | --- | ---: |
| ECR-0023 | HM-RM-0003 | Obsolete | 119 |
| ECR-0021 | SV-PU-0016 | Spec Update | 102 |
| ECR-0019 | SV-SF-0028 | Spec Update | 97 |
| ECR-0044 | HM-SF-0036 | Obsolete | 85 |
| ECR-0016 | PS-PU-0034 | Supplier Change | 79 |
| ECR-0005 | SV-SF-0026 | Supplier Change | 78 |
| ECR-0009 | SV-RM-0008 | Obsolete | 78 |
| ECR-0029 | PL-PU-0018 | Supplier Change | 70 |
