"""Master-data schema, controlled vocabularies, coding rule and data dictionary.

This module is the single source of truth for what a valid material record
looks like. The generator builds records against it, the quality engine checks
records against it, and the data dictionary is derived from it — so the three
never drift apart.

Domain: industrial-automation product data (servo drives, PLCs, inverters,
motors, …), the kind of catalogue a product-data / PLM engineer governs.
"""

from __future__ import annotations

from dataclasses import dataclass

# --- controlled vocabularies ------------------------------------------------
# (code, label) — the two-letter code is the prefix used by the material-code
# coding rule below.
PRODUCT_FAMILIES = [
    ("SV", "Servo Drive"),
    ("PL", "PLC Controller"),
    ("HM", "HMI Panel"),
    ("IV", "Frequency Inverter"),
    ("MT", "Servo Motor"),
    ("SN", "Sensor"),
    ("CB", "Cable & Connector"),
    ("PS", "Power Supply"),
]
FAMILY_CODES = [c for c, _ in PRODUCT_FAMILIES]
FAMILY_LABEL = dict(PRODUCT_FAMILIES)

# Material type drives where a part sits in the BOM.
MATERIAL_TYPES = [
    ("FG", "Finished Good"),
    ("SF", "Semi-Finished"),
    ("RM", "Raw Material"),
    ("PU", "Purchased Part"),
]
TYPE_CODES = [c for c, _ in MATERIAL_TYPES]
TYPE_LABEL = dict(MATERIAL_TYPES)

UOMS = ["PCS", "SET", "M", "KG", "ROLL"]
STATUSES = ["Active", "Obsolete", "Draft"]
LIFECYCLES = ["NPI", "Mass", "EOL"]
PLANTS = ["SZ01", "SH02", "XM03"]
REVISIONS = ["A", "B", "C", "D"]

# The 18 core fields of the material master, in canonical order.
FIELDS = [
    "material_code", "material_name", "product_family", "material_type", "uom",
    "spec", "status", "unit_cost", "lead_time_days", "supplier_code",
    "weight_kg", "revision", "safety_stock", "created_date", "last_changed_date",
    "drawing_no", "lifecycle", "plant_code",
]

REQUIRED_FIELDS = ["material_code", "material_name", "product_family",
                   "material_type", "uom", "status"]


@dataclass
class DictEntry:
    name: str
    dtype: str
    required: bool
    description: str
    allowed: str = ""


# Data dictionary — derived once, exported to reports and the dashboard.
DATA_DICTIONARY = [
    DictEntry("material_code", "string", True,
              "Unique part number. Coding rule: <FAMILY>-<TYPE>-<4-digit seq>.",
              "e.g. SV-FG-0001"),
    DictEntry("material_name", "string", True, "Human-readable part name."),
    DictEntry("product_family", "enum", True, "Product line the part belongs to.",
              "/".join(FAMILY_CODES)),
    DictEntry("material_type", "enum", True, "Position in the make/buy structure.",
              "/".join(TYPE_CODES)),
    DictEntry("uom", "enum", True, "Base unit of measure.", "/".join(UOMS)),
    DictEntry("spec", "string", False, "Short technical specification."),
    DictEntry("status", "enum", True, "Lifecycle status of the master record.",
              "/".join(STATUSES)),
    DictEntry("unit_cost", "decimal", False, "Standard unit cost (must be > 0)."),
    DictEntry("lead_time_days", "int", False, "Replenishment lead time (>= 0)."),
    DictEntry("supplier_code", "string", False, "Preferred supplier (buy parts)."),
    DictEntry("weight_kg", "decimal", False, "Net weight in kilograms."),
    DictEntry("revision", "enum", False, "Engineering revision letter.",
              "/".join(REVISIONS)),
    DictEntry("safety_stock", "int", False, "Safety stock quantity (>= 0)."),
    DictEntry("created_date", "date", False, "Record creation date (ISO)."),
    DictEntry("last_changed_date", "date", False, "Last change date (ISO)."),
    DictEntry("drawing_no", "string", False, "Engineering drawing reference."),
    DictEntry("lifecycle", "enum", False, "Product lifecycle phase.",
              "/".join(LIFECYCLES)),
    DictEntry("plant_code", "enum", False, "Owning manufacturing plant.",
              "/".join(PLANTS)),
]


def expected_prefix(family_code: str, type_code: str) -> str:
    """The prefix a compliant material_code must start with."""
    return f"{family_code}-{type_code}-"


def is_code_compliant(code: str, family_code: str, type_code: str) -> bool:
    """Coding-rule check: <FAMILY>-<TYPE>-<4 digits>."""
    prefix = expected_prefix(family_code, type_code)
    if not code.startswith(prefix):
        return False
    seq = code[len(prefix):]
    return len(seq) == 4 and seq.isdigit()
