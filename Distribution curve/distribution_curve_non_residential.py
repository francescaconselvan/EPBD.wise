"""
Generates a standalone interactive HTML for PED Distribution - Non-Residential Sector.
Uses Plotly.js (CDN): click legend items to show/hide scenarios, select country from dropdown.
"""

import json
import pandas as pd
from pathlib import Path
from datetime import date

# ── Configuration ────────────────────────────────────────────────────────────

INPUT_FOLDER = Path(
    r"c:\Users\fc\Documents\GitHub repository\EPBD.wise"
    r"\Distribution curve\2026-02-18T11-38-31_output_25_12_13_tertiary"
)
OUTPUT_HTML = Path(
    r"c:\Users\fc\Documents\GitHub repository\EPBD.wise"
    r"\Distribution curve\figures"
) / f"{date.today()}_distribution_curve_non_residential.html"

COUNTRY_NAMES = {
    "DEU": "Germany",
    "FIN": "Finland",
    "SWE": "Sweden",
    "FRA": "France",
    "IRL": "Ireland",
}

SCENARIOS = {
    "Baseline 2020":  "Status quo 2020",
    "Regulatory+":    "9_nofoss_co2_75_low_pef_install_iopt_MEPS",
    "Mix":            "6_co2_300_install_iopt_MEPS_sub",
    "Regulatory":     "5_low_pol_co2_75_low_pef_install_iopt_MEPS_sub",
}

# All 6 building categories × 2 service factors
BUILDING_CATEGORIES = [
    "Offices",
    "Wholesale and retail",
    "Hotels and restaurants",
    "Health",
    "Education",
    "Others",
]

SERVICE_FACTORS = ["exclusive SF", "inclusive SF"]

GROUPS = [
    (bcat, sf)
    for sf in SERVICE_FACTORS
    for bcat in BUILDING_CATEGORIES
]

# ── Data processing ───────────────────────────────────────────────────────────

def process_country(df):
    available = set(df["scenario"].unique())
    x_offset = 0
    result = {"scenarios": {}, "thresholds": [], "separators": []}

    for lbl, scen_name in SCENARIOS.items():
        if scen_name in available:
            result["scenarios"][lbl] = []

    prev_sf = None
    for (bcat, sf) in GROUPS:
        mask = (df["building_category"] == bcat) & (df["service_factor"] == sf)
        group_df = df[mask]

        baseline_grp = (
            group_df[group_df["scenario"] == SCENARIOS["Baseline 2020"]]
            .sort_values("PED_rank")
        )
        if baseline_grp.empty:
            continue

        x_max = baseline_grp["gross_floor_area_cum_sum"].max()
        threshold_val = baseline_grp["threshold"].iloc[0]

        # Record separator between service factor blocks
        if prev_sf is not None and sf != prev_sf:
            result["separators"].append(round(x_offset / 1e6, 4))
        prev_sf = sf

        for lbl, scen_name in SCENARIOS.items():
            if scen_name not in available:
                continue
            scen_grp = (
                group_df[group_df["scenario"] == scen_name]
                .sort_values("PED_rank")
            )
            if scen_grp.empty:
                continue
            x = ((scen_grp["gross_floor_area_cum_sum"] + x_offset) / 1e6).round(4).tolist()
            y = scen_grp["primary_energy_demand"].round(2).tolist()
            result["scenarios"][lbl].append({"x": x, "y": y})

        result["thresholds"].append({
            "x0": round(x_offset / 1e6, 4),
            "x1": round((x_offset + x_max) / 1e6, 4),
            "value": round(threshold_val, 2),
            "label": bcat,
            "sf": sf,
        })
        x_offset += x_max

    return result


# ── Build dataset for all countries ──────────────────────────────────────────

all_data = {}
for file in sorted(INPUT_FOLDER.glob("*.xlsx")):
    parts = file.stem.split("_")
    try:
        idx = parts.index("Ergebnisse")
        country_code = parts[idx + 1]
    except (ValueError, IndexError):
        country_code = file.stem

    country_name = COUNTRY_NAMES.get(country_code, country_code)
    print(f"Processing {country_name}...")
    df = pd.read_excel(file)
    all_data[country_name] = process_country(df)

# ── Generate HTML ─────────────────────────────────────────────────────────────

json_data = json.dumps(all_data, separators=(",", ":"))

html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>PED Distribution – Non-Residential Sector</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    body  {{ font-family: Arial, sans-serif; margin: 30px; background: #fff; color: #222; }}
    .bar  {{ display: flex; align-items: center; gap: 16px; margin-bottom: 18px; flex-wrap: wrap; }}
    label {{ font-weight: bold; font-size: 14px; }}
    select {{ font-size: 14px; padding: 5px 10px; border-radius: 4px; border: 1px solid #bbb; cursor: pointer; }}
    .hint {{ font-size: 12px; color: #777; }}
    #chart {{ width: 100%; max-width: 1100px; height: 700px; }}
  </style>
</head>
<body>
  <div class="bar">
    <label for="csel">Country:</label>
    <select id="csel" onchange="plotCountry(this.value)"></select>
    <span class="hint">&#128161; Click a legend item to show / hide that scenario</span>
  </div>
  <div id="chart"></div>

  <script>
  const ALL_DATA = {json_data};

  const COLORS = {{
    "Baseline 2020": "#2b6cb0",
    "Regulatory+":   "#6b21a8",
    "Regulatory":    "#22d3ee",
    "Mix":           "#f97316"
  }};
  const THRESH_COLOR = "#84cc16";

  function plotCountry(country) {{
    const cd   = ALL_DATA[country];
    const traces = [];

    // One legendgroup per scenario label — all segments toggle together
    for (const [label, segments] of Object.entries(cd.scenarios)) {{
      let first = true;
      for (const seg of segments) {{
        traces.push({{
          x: seg.x, y: seg.y,
          mode: "lines",
          name: label,
          legendgroup: label,
          showlegend: first,
          line: {{ color: COLORS[label] ?? "#888", width: 1.5 }},
          hovertemplate: "<b>" + label + "</b><br>PED: %{{y:.1f}} kWh/(m²·yr)<extra></extra>"
        }});
        first = false;
      }}
    }}

    // Threshold lines — all toggle together
    let firstT = true;
    for (const seg of cd.thresholds) {{
      traces.push({{
        x: [seg.x0, seg.x1], y: [seg.value, seg.value],
        mode: "lines",
        name: "Threshold 2033",
        legendgroup: "Threshold 2033",
        showlegend: firstT,
        line: {{ color: THRESH_COLOR, width: 2 }},
        hovertemplate: "<b>Threshold 2033</b> – " + seg.label + "<br>%{{y:.1f}} kWh/(m²·yr)<extra></extra>"
      }});
      firstT = false;
    }}

    // Build shapes: vertical separator between service factor blocks + building category dividers
    const shapes = [];
    const annotations = [];

    // Thin vertical lines between each threshold segment (building category boundaries)
    for (let i = 0; i < cd.thresholds.length - 1; i++) {{
      const t = cd.thresholds[i];
      const next = cd.thresholds[i + 1];
      // Only draw if same service factor block
      if (t.sf === next.sf) {{
        shapes.push({{
          type: "line", x0: t.x1, x1: t.x1, y0: 0, y1: 1,
          xref: "x", yref: "paper",
          line: {{ color: "#ddd", width: 1, dash: "dot" }}
        }});
      }}
    }}

    // Bold separator between exclusive SF and inclusive SF blocks
    for (const sep of cd.separators) {{
      shapes.push({{
        type: "line", x0: sep, x1: sep, y0: 0, y1: 1,
        xref: "x", yref: "paper",
        line: {{ color: "#999", width: 2 }}
      }});
    }}

    // Category labels below x-axis: centred over each segment
    for (const t of cd.thresholds) {{
      const xMid = (t.x0 + t.x1) / 2;
      annotations.push({{
        x: xMid, y: -0.06, xref: "x", yref: "paper",
        text: t.label, showarrow: false,
        font: {{ size: 9, color: "#555" }},
        textangle: -30, xanchor: "right"
      }});
    }}

    // Service factor block labels — placed inside the plot area at the top
    const sfGroups = {{}};
    for (const t of cd.thresholds) {{
      if (!sfGroups[t.sf]) sfGroups[t.sf] = {{ x0: t.x0, x1: t.x1 }};
      else sfGroups[t.sf].x1 = t.x1;
    }}
    for (const [sf, range] of Object.entries(sfGroups)) {{
      annotations.push({{
        x: (range.x0 + range.x1) / 2, y: 0.97, xref: "x", yref: "paper",
        text: "<b>" + sf + "</b>", showarrow: false,
        font: {{ size: 13, color: "#444" }},
        bgcolor: "rgba(255,255,255,0.7)", borderpad: 4
      }});
    }}

    Plotly.newPlot("chart", traces, {{
      title: {{ text: "PED Distribution and MEPS Thresholds – non-residential sector – " + country, font: {{ size: 15 }} }},
      xaxis: {{ title: "", showgrid: false, zeroline: false, showticklabels: false }},
      yaxis: {{ title: "Specific PED (kWh/(m²·yr))", rangemode: "tozero", gridcolor: "#e0e0e0" }},
      legend: {{ x: 1.01, xanchor: "left", y: 1, bgcolor: "rgba(255,255,255,0.9)", bordercolor: "#ccc", borderwidth: 1 }},
      hovermode: "closest",
      plot_bgcolor: "white",
      paper_bgcolor: "white",
      margin: {{ l: 70, r: 170, t: 60, b: 110 }},
      shapes: shapes,
      annotations: annotations
    }}, {{ responsive: true }});
  }}

  // Populate dropdown
  const sel = document.getElementById("csel");
  for (const c of Object.keys(ALL_DATA)) {{
    const o = document.createElement("option");
    o.value = o.textContent = c;
    sel.appendChild(o);
  }}

  plotCountry(Object.keys(ALL_DATA)[0]);
  </script>
</body>
</html>"""

OUTPUT_HTML.parent.mkdir(exist_ok=True)
OUTPUT_HTML.write_text(html, encoding="utf-8")
print(f"\nSaved: {OUTPUT_HTML}")
