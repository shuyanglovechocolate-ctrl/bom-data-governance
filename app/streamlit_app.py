"""Interactive governance console (optional).

    pip install streamlit
    streamlit run app/streamlit_app.py

Reuses the exact same pipeline modules as the batch run, so the interactive
numbers match the committed reports. Uses only stdlib + streamlit (no pandas
required); tables are passed as list-of-dicts.
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from src import generate, db, quality, impact, bom as B, schema as S


@st.cache_resource
def load(seed: int, n: int):
    data = generate.generate_all(n, seed)
    conn = db.build_db(data, ":memory:")
    return conn


st.set_page_config(page_title="Product Data & BOM Governance", layout="wide")
st.title("Product Data & BOM Governance Console")
st.caption("Synthetic industrial-automation catalogue — material master + multi-level BOM. "
           "Not any real company's data.")

with st.sidebar:
    st.header("Run config")
    n = st.slider("Materials", 400, 3000, 1200, step=200)
    seed = st.number_input("Seed", value=42, step=1)

conn = load(int(seed), int(n))
counts = db.counts(conn)
q = quality.run_quality(conn)
im = impact.analyse_changes(conn)
children, parents, master = B.load_graph(conn)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Materials", f"{counts['materials']:,}")
c2.metric("BOM lines", f"{counts['bom_lines']:,}")
c3.metric("Families", counts["families"])
c4.metric("Eng. changes", counts["changes"])
c5.metric("Quality score", f"{q['quality_score']:.1%}")

tab1, tab2, tab3, tab4 = st.tabs(
    ["Data quality", "BOM where-used", "Change impact", "Data dictionary"])

with tab1:
    st.subheader("Violations by rule")
    st.bar_chart({q["labels"][k]: v for k, v in q["per_rule"].items()})
    st.write({"cycles": len(B.find_cycles(children)),
              "total_violations": q["total_violations"]})

with tab2:
    st.subheader("Where-used (change blast radius)")
    codes = sorted({r[0] for r in conn.execute(
        "SELECT child_code FROM bom_lines")} & master)
    pick = st.selectbox("Component", codes[:2000] if codes else [""])
    if pick:
        clean, _ = B.analysis_graph(conn)
        dag = B.acyclic_child_map(clean)
        used = B.where_used(B.invert(dag), pick)
        fg = {r[0] for r in conn.execute(
            "SELECT material_code FROM material_master WHERE material_type='FG'")}
        st.write(f"Used by **{len(used)}** assemblies, of which "
                 f"**{len(used & fg)}** are finished goods.")
        st.write(sorted(used & fg)[:50])

with tab3:
    st.subheader("Top engineering changes by impact")
    st.dataframe(im["changes"][:30], use_container_width=True)

with tab4:
    st.subheader("Master-data dictionary")
    st.dataframe([{"field": e.name, "type": e.dtype, "required": e.required,
                   "allowed": e.allowed, "description": e.description}
                  for e in S.DATA_DICTIONARY], use_container_width=True)
