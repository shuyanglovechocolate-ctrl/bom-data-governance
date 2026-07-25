# Material Master — Data Dictionary

| Field | Type | Required | Allowed | Description |
| --- | --- | :---: | --- | --- |
| `material_code` | string | ✓ | e.g. SV-FG-0001 | Unique part number. Coding rule: <FAMILY>-<TYPE>-<4-digit seq>. |
| `material_name` | string | ✓ |  | Human-readable part name. |
| `product_family` | enum | ✓ | SV/PL/HM/IV/MT/SN/CB/PS | Product line the part belongs to. |
| `material_type` | enum | ✓ | FG/SF/RM/PU | Position in the make/buy structure. |
| `uom` | enum | ✓ | PCS/SET/M/KG/ROLL | Base unit of measure. |
| `spec` | string |  |  | Short technical specification. |
| `status` | enum | ✓ | Active/Obsolete/Draft | Lifecycle status of the master record. |
| `unit_cost` | decimal |  |  | Standard unit cost (must be > 0). |
| `lead_time_days` | int |  |  | Replenishment lead time (>= 0). |
| `supplier_code` | string |  |  | Preferred supplier (buy parts). |
| `weight_kg` | decimal |  |  | Net weight in kilograms. |
| `revision` | enum |  | A/B/C/D | Engineering revision letter. |
| `safety_stock` | int |  |  | Safety stock quantity (>= 0). |
| `created_date` | date |  |  | Record creation date (ISO). |
| `last_changed_date` | date |  |  | Last change date (ISO). |
| `drawing_no` | string |  |  | Engineering drawing reference. |
| `lifecycle` | enum |  | NPI/Mass/EOL | Product lifecycle phase. |
| `plant_code` | enum |  | SZ01/SH02/XM03 | Owning manufacturing plant. |
