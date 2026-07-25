"""Generate human-facing artefacts from a governance run.

  * reports/data_dictionary.csv / .md   -- the 18-field master-data dictionary
  * reports/data_quality_report.md      -- narrative quality + structure report
  * docs/index.html                     -- self-contained static dashboard

    python -m src.pipeline && python -m src.report
"""

from __future__ import annotations

import csv
import json
import os

from . import schema as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATS_PATH = os.path.join(ROOT, "reports", "stats.json")
DICT_CSV = os.path.join(ROOT, "reports", "data_dictionary.csv")
DICT_MD = os.path.join(ROOT, "reports", "data_dictionary.md")
MD_PATH = os.path.join(ROOT, "reports", "data_quality_report.md")
DOCS_DIR = os.path.join(ROOT, "docs")
HTML_PATH = os.path.join(DOCS_DIR, "index.html")


def _load() -> dict:
    with open(STATS_PATH, encoding="utf-8") as fh:
        return json.load(fh)


# --- data dictionary --------------------------------------------------------
def write_data_dictionary() -> None:
    with open(DICT_CSV, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["field", "type", "required", "allowed_values", "description"])
        for e in S.DATA_DICTIONARY:
            w.writerow([e.name, e.dtype, "Y" if e.required else "", e.allowed, e.description])

    lines = ["# Material Master — Data Dictionary", "",
             "| Field | Type | Required | Allowed | Description |",
             "| --- | --- | :---: | --- | --- |"]
    for e in S.DATA_DICTIONARY:
        lines.append(f"| `{e.name}` | {e.dtype} | {'✓' if e.required else ''} | "
                     f"{e.allowed} | {e.description} |")
    with open(DICT_MD, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


# --- quality report ---------------------------------------------------------
def write_markdown(stats: dict) -> None:
    c, q, st, im = stats["counts"], stats["quality"], stats["structure"], stats["impact"]
    cfg = stats["config"]
    L = q["labels"]
    lines = [
        "# Product Data Governance — Quality Report", "",
        f"*Real run — {cfg['n_materials']} materials, seed={cfg['seed']}. "
        f"Reproduce with* `python -m src.pipeline --n {cfg['n_materials']} --seed {cfg['seed']}`.",
        "", "## Inventory", "",
        f"- Materials: **{c['materials']:,}** across **{c['families']}** product families",
        f"- BOM lines: **{c['bom_lines']:,}**",
        f"- Engineering changes: **{c['changes']}**",
        f"- **Data quality score: {q['quality_score']:.1%}** "
        f"({q['total_violations']} violations across {len(q['per_rule'])} rules)",
        "", "## Quality violations by rule", "",
        "| Rule | Description | Violations |", "| --- | --- | ---: |",
    ]
    for rid, n in sorted(q["per_rule"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| {rid} | {L[rid]} | {n} |")

    lines += ["", "## BOM structure", "",
              f"- Cycles detected: **{st['cycles']}**",
              f"- Orphan materials (unused, no components): **{st['orphans']}**",
              f"- Max BOM levels (validated view): **{st['max_bom_levels']}**",
              "", "## Engineering-change impact", "",
              f"- Avg finished goods affected per change: **{im['avg_affected_fg']}**",
              f"- Max finished goods affected by one change: **{im['max_affected_fg']}**",
              f"- High-impact changes (>=3 finished goods): **{im['high_impact_changes']}**",
              "", "| ECR | Material | Change | Affected FG |", "| --- | --- | --- | ---: |"]
    for ch in im["top_changes"]:
        lines.append(f"| {ch['ecr_id']} | {ch['material_code']} | {ch['change_type']} "
                     f"| {ch['affected_finished_goods']} |")

    with open(MD_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


# --- dashboard --------------------------------------------------------------
def write_dashboard(stats: dict) -> None:
    os.makedirs(DOCS_DIR, exist_ok=True)
    dd = [{"name": e.name, "dtype": e.dtype, "required": e.required,
           "allowed": e.allowed, "description": e.description} for e in S.DATA_DICTIONARY]
    payload = json.dumps({"stats": stats, "dictionary": dd}, ensure_ascii=False)
    html = _DASHBOARD_TEMPLATE.replace("/*__DATA__*/", payload)
    with open(HTML_PATH, "w", encoding="utf-8") as fh:
        fh.write(html)


def generate_all() -> None:
    stats = _load()
    write_data_dictionary()
    write_markdown(stats)
    write_dashboard(stats)
    for p in (DICT_CSV, DICT_MD, MD_PATH, HTML_PATH):
        print(f"wrote {p}")


_DASHBOARD_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Product Data & BOM Governance · Quality Dashboard</title>
<style>
  /* Single-theme white technical report. Fixed colours, monochrome charts. */
  :root{
    --bg:#ffffff;--track:#f0f0f0;--ink:#111111;--muted:#555;--faint:#8a8a8a;
    --line:#e4e4e4;--rule:#111;--good:#1a1a1a;--warn:#b45309;
    --c1:#111;--c2:#3d3d3d;--c3:#606060;--c4:#7a7a7a;--c5:#9a9a9a;--c6:#b8b8b8;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;
    line-height:1.55;-webkit-font-smoothing:antialiased}
  .wrap{max-width:900px;margin:0 auto;padding:52px 28px 80px}
  .masthead{border-bottom:2px solid var(--rule);padding-bottom:18px}
  .eyebrow{font-family:ui-monospace,"SF Mono",Menlo,monospace;font-size:.7rem;letter-spacing:.14em;
    text-transform:uppercase;color:var(--muted);margin:0 0 10px}
  h1{font-family:Georgia,"Times New Roman",serif;font-weight:600;
    font-size:clamp(1.5rem,3.6vw,2.1rem);margin:0 0 10px;letter-spacing:-.01em;line-height:1.15}
  .sub{color:var(--muted);max-width:66ch;margin:0;font-size:.95rem}
  .repro{font-family:ui-monospace,Menlo,monospace;font-size:.76rem;color:var(--ink);
    background:var(--track);border:1px solid var(--line);border-radius:5px;
    padding:7px 11px;display:inline-block;margin-top:16px}
  .kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0;margin:30px 0;
    border:1px solid var(--line)}
  .kpi{padding:16px 18px;border-right:1px solid var(--line)}
  .kpi:last-child{border-right:0}
  .kpi .v{font-family:ui-monospace,Menlo,monospace;font-size:1.55rem;font-weight:600;
    color:var(--ink);font-variant-numeric:tabular-nums;letter-spacing:-.02em}
  .kpi .k{font-size:.73rem;color:var(--muted);margin-top:5px;text-transform:uppercase;letter-spacing:.04em}
  .section{margin-top:42px}
  .section > h2{font-family:Georgia,serif;font-size:1.16rem;font-weight:600;margin:0 0 3px;
    padding-bottom:8px;border-bottom:1px solid var(--line)}
  .section p.note{color:var(--muted);font-size:.83rem;margin:8px 0 18px}
  .grid2{display:grid;grid-template-columns:1.2fr 1fr;gap:40px;align-items:start}
  @media (max-width:720px){.grid2{grid-template-columns:1fr;gap:32px}}
  .bar-row{display:grid;grid-template-columns:170px 1fr 38px;align-items:center;gap:12px;margin:10px 0}
  .bar-label{font-size:.82rem;color:var(--ink)}
  .bar-track{background:var(--track);height:14px;overflow:hidden}
  .bar-fill{height:100%}
  .bar-val{font-family:ui-monospace,Menlo,monospace;font-size:.8rem;color:var(--ink);text-align:right;
    font-variant-numeric:tabular-nums}
  .facts{display:flex;flex-direction:column;gap:0;border:1px solid var(--line)}
  .fact{display:flex;justify-content:space-between;padding:12px 14px;border-bottom:1px solid var(--line)}
  .fact:last-child{border-bottom:0}
  .fact .k{color:var(--muted);font-size:.85rem}
  .fact .v{font-family:ui-monospace,Menlo,monospace;font-weight:600;font-variant-numeric:tabular-nums}
  table{width:100%;border-collapse:collapse;margin-top:4px;font-size:.85rem}
  th,td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line)}
  th{color:var(--faint);font-weight:600;font-size:.71rem;text-transform:uppercase;letter-spacing:.05em}
  td.num{text-align:right;font-family:ui-monospace,Menlo,monospace;font-variant-numeric:tabular-nums}
  td.mono{font-family:ui-monospace,Menlo,monospace;font-size:.8rem}
  .req{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--ink)}
  .scroll{overflow-x:auto}
  footer{margin-top:48px;color:var(--faint);font-size:.77rem;border-top:2px solid var(--rule);padding-top:16px}
</style>
</head>
<body>
<div class="wrap">
  <div class="masthead">
    <p class="eyebrow">Product Master Data · Engineering BOM · Data Governance</p>
    <h1>Product Data &amp; BOM Governance Report</h1>
    <p class="sub">Synthetic industrial-automation catalogue (servo drives, PLCs, inverters, …):
    material master + multi-level BOM + engineering-change log, loaded into SQLite and put through
    a coding-rule / data-dictionary / structure-validation / change-impact governance pipeline.
    Every figure is computed from a reproducible run. Synthetic data — not any real company.</p>
    <div class="repro" id="repro"></div>
  </div>

  <div class="kpis" id="kpis"></div>

  <div class="section">
    <div class="grid2">
      <div>
        <h2>Data-quality violations by rule</h2>
        <p class="note">Six governance rules, each rediscovered from the data alone.</p>
        <div id="bars"></div>
      </div>
      <div>
        <h2>BOM structure</h2>
        <p class="note">Structural integrity of the bill of materials.</p>
        <div class="facts" id="structure"></div>
      </div>
    </div>
  </div>

  <div class="section">
    <h2>Engineering-change impact</h2>
    <p class="note">Where-used analysis on the validated BOM — finished goods affected by each change.</p>
    <div class="scroll"><table id="impact">
      <thead><tr><th>ECR</th><th>Material</th><th>Change type</th><th>Status</th>
        <th class="num">Assemblies</th><th class="num">Finished goods</th></tr></thead>
      <tbody></tbody>
    </table></div>
  </div>

  <div class="section">
    <h2>Materials by product family</h2>
    <div id="family"></div>
  </div>

  <div class="section">
    <h2>Master-data dictionary (18 fields)</h2>
    <p class="note">Governed schema: dot = required field.</p>
    <div class="scroll"><table id="dict">
      <thead><tr><th>Field</th><th>Type</th><th>Req</th><th>Allowed</th><th>Description</th></tr></thead>
      <tbody></tbody>
    </table></div>
  </div>

  <footer>
    Reproducible · deterministic seed · standard-library SQLite · no external dependencies.
    Reports under <code>reports/</code>; interactive Streamlit app under <code>app/</code>.
  </footer>
</div>

<script>
const DATA = /*__DATA__*/;
const S = DATA.stats, DD = DATA.dictionary;
const CBANK=["--c1","--c2","--c3","--c4","--c5","--c6"];
const cssv=n=>getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const esc=s=>String(s).replace(/</g,"&lt;");

document.getElementById("repro").textContent =
  `python -m src.pipeline --n ${S.config.n_materials} --seed ${S.config.seed}`;

// KPIs
const kpis=[
  ["Materials", S.counts.materials.toLocaleString()],
  ["BOM lines", S.counts.bom_lines.toLocaleString()],
  ["Product families", S.counts.families],
  ["Eng. changes", S.counts.changes],
  ["Quality score", (S.quality.quality_score*100).toFixed(1)+"%"],
];
document.getElementById("kpis").innerHTML=kpis.map(
  ([k,v])=>`<div class="kpi"><div class="v">${v}</div><div class="k">${k}</div></div>`).join("");

// Violation bars
const L=S.quality.labels;
const cats=Object.entries(S.quality.per_rule).sort((a,b)=>b[1]-a[1]);
const maxc=Math.max(...cats.map(c=>c[1]),1);
document.getElementById("bars").innerHTML=cats.map(([rid,n],i)=>{
  const w=(n/maxc*100).toFixed(1),col=cssv(CBANK[i%CBANK.length]);
  return `<div class="bar-row"><div class="bar-label">${L[rid]}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${w}%;background:${col}"></div></div>
    <div class="bar-val">${n}</div></div>`;
}).join("");

// Structure facts
const st=S.structure;
document.getElementById("structure").innerHTML=[
  ["BOM cycles detected", st.cycles],
  ["Orphan materials", st.orphans],
  ["Max BOM levels", st.max_bom_levels],
  ["Avg finished goods / change", S.impact.avg_affected_fg],
  ["Max finished goods / change", S.impact.max_affected_fg],
].map(([k,v])=>`<div class="fact"><span class="k">${k}</span><span class="v">${v}</span></div>`).join("");

// Impact table
document.querySelector("#impact tbody").innerHTML=S.impact.top_changes.map(c=>
  `<tr><td class="mono">${c.ecr_id}</td><td class="mono">${esc(c.material_code)}</td>
   <td>${c.change_type}</td><td>${c.status}</td>
   <td class="num">${c.affected_assemblies}</td><td class="num">${c.affected_finished_goods}</td></tr>`
).join("");

// Family bars
const fam=S.by_family, maxf=Math.max(...fam.map(f=>f.n),1);
document.getElementById("family").innerHTML=fam.map((f,i)=>{
  const w=(f.n/maxf*100).toFixed(1),col=cssv(CBANK[i%CBANK.length]);
  return `<div class="bar-row"><div class="bar-label">${f.fam}</div>
    <div class="bar-track"><div class="bar-fill" style="width:${w}%;background:${col}"></div></div>
    <div class="bar-val">${f.n}</div></div>`;
}).join("");

// Data dictionary
document.querySelector("#dict tbody").innerHTML=DD.map(e=>
  `<tr><td class="mono">${e.name}</td><td>${e.dtype}</td>
   <td>${e.required?'<span class="req"></span>':''}</td>
   <td class="mono">${esc(e.allowed)}</td><td>${esc(e.description)}</td></tr>`
).join("");
</script>
</body>
</html>"""


if __name__ == "__main__":
    generate_all()
