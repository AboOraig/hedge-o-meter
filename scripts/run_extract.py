"""M1: run the rule-based extractor on all reports and summarise (aggregates only).

    python scripts/run_extract.py --data data/iu_xray --out outputs/m1

Writes under --out (git-ignored, no report text inside):
  statements.csv    one row per (report, sentence, finding mention): polarity, cue class, flags
  report_status.csv one row per (report, finding group): status, hedge class, flags, eligibility, MeSH-coded
  m1_summary.md     counts per finding group and hedge class  (safe to share)
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from hedgeometer.extract import CLASS_NAMES, GROUPS, extract_all, mesh_coded, report_status
from hedgeometer.io import load_reports


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rep = load_reports(args.data)
    st = extract_all(rep)
    rs = report_status(st)
    mesh = dict(zip(rep["uid"], rep["MeSH"]))
    rs["mesh_coded"] = [mesh_coded(mesh[u], g) for u, g in zip(rs["uid"], rs["group"])]
    st.to_csv(out / "statements.csv", index=False)
    rs.to_csv(out / "report_status.csv", index=False)

    md = [f"# M1 extraction summary\n", f"reports: {len(rep)}; statements: {len(st)}; (report, group) pairs: {len(rs)}\n",
          "## Status per finding group (reports)\n",
          "| group | tier | asserted | negated | hedged | conflict | hedged & eligible | MeSH-coded (all) |", "|---|---|---|---|---|---|---|---|"]
    for g, (_, tier) in GROUPS.items():
        d = rs[rs["group"] == g]
        c = d["status"].value_counts()
        md.append(f"| {g} | {tier} | {c.get('asserted', 0)} | {c.get('negated', 0)} | {c.get('hedged', 0)} | {c.get('conflict', 0)} | "
                  f"{int(d['eligible'].sum())} | {int(d['mesh_coded'].sum())} |")
    md += ["\n'eligible' = hedged with a single cue class and no XXXX in the hedge scope and no recommendation wording.\n",
           "## Eligible hedged reports: finding group x hedge class\n"]
    el = rs[rs["eligible"]]
    ct = pd.crosstab(el["group"], el["hedge_class"]).reindex(columns=CLASS_NAMES, fill_value=0)
    ct["total"] = ct.sum(axis=1)
    md.append("| group | " + " | ".join(ct.columns) + " |\n|" + "---|" * (len(ct.columns) + 1))
    for g, row in ct.iterrows():
        md.append(f"| {g} | " + " | ".join(str(int(v)) for v in row) + " |")
    md.append("| **all** | " + " | ".join(str(int(v)) for v in ct.sum()) + " |")
    md += ["\n## Why hedged reports are not eligible (reports, a report can have several reasons)\n", "| reason | reports |", "|---|---|"]
    h = rs[rs["status"] == "hedged"]
    md.append(f"| mixed hedge classes | {int((h['hedge_class'] == 'mixed').sum())} |")
    for fl in ["xxxx", "recommendation", "known_prior", "differential"]:
        md.append(f"| flag {fl} | {int(h['flags'].str.contains(fl).sum())} |")
    md += ["\n## Preview of H4: share of hedged-eligible reports whose finding is MeSH-coded, by hedge class\n", "| class | eligible reports | MeSH-coded | share |", "|---|---|---|---|"]
    for c in CLASS_NAMES:
        d = el[el["hedge_class"] == c]
        md.append(f"| {c} | {len(d)} | {int(d['mesh_coded'].sum())} | {100 * d['mesh_coded'].mean():.0f}% |" if len(d) else f"| {c} | 0 | 0 | - |")
    (out / "m1_summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
