"""M0: inspect the IU X-ray download. Read-only; writes a JSON summary and a Markdown report.

    python scripts/inspect_data.py --data data/iu_xray --out outputs/m0
    python scripts/inspect_data.py --data data/iu_xray --out outputs/m0 --image-sample 100

Nothing here modifies the dataset. The hedge lexicon below is a STARTER list used only to count how
frequent hedging is; the real lexicon is built and validated in M1/M2.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import Counter
from pathlib import Path

import numpy as np

from hedgeometer.io import (TEXT_COLS, count_xxxx, load_projections, load_reports, n_words, sentences,
                            split_mesh, split_term)

STARTER_HEDGES = [
    "cannot be excluded", "cannot be ruled out", "cannot exclude", "not excluded", "cannot rule out",
    "possible", "possibly", "probable", "probably", "likely", "suspicious", "suspect", "questionable",
    "equivocal", "suggest", "suggestive", "concern for", "consistent with", "compatible with", "versus",
    "differential", "borderline", "uncertain", "may represent", "may be", "might", "could be", "could represent",
    "cannot be entirely", "not entirely excluded", "if any",
]


def pct(a, b):
    return round(100.0 * a / b, 2) if b else 0.0


def describe(x):
    x = np.asarray(x, float)
    if x.size == 0:
        return {}
    q = np.percentile(x, [0, 25, 50, 75, 100])
    return {"mean": round(float(x.mean()), 2), "min": q[0], "p25": q[1], "median": q[2], "p75": q[3], "max": q[4]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="folder with indiana_reports.csv, indiana_projections.csv, images_normalized/")
    ap.add_argument("--out", required=True)
    ap.add_argument("--image-dir", default=None, help="default: <data>/images_normalized")
    ap.add_argument("--image-sample", type=int, default=50, help="how many images to open to read their size")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    data = Path(args.data)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    img_dir = Path(args.image_dir) if args.image_dir else data / "images_normalized"
    rep, proj = load_reports(data), load_projections(data)
    S: dict = {}

    # ---- basic shape ----
    S["n_reports"] = len(rep)
    S["n_unique_uid_reports"] = int(rep["uid"].nunique())
    S["n_projection_rows"] = len(proj)
    S["n_unique_uid_projections"] = int(proj["uid"].nunique())
    ur, up = set(rep["uid"]), set(proj["uid"])
    S["uids_in_reports_not_projections"] = len(ur - up)
    S["uids_in_projections_not_reports"] = len(up - ur)

    # ---- missing text ----
    S["missing_pct"] = {c: pct(int(rep[c].isna().sum()), len(rep)) for c in TEXT_COLS + ["MeSH", "Problems"]}
    both_empty = rep["findings"].isna() & rep["impression"].isna()
    S["reports_without_findings_and_impression"] = int(both_empty.sum())

    # ---- de-identification tokens ----
    for c in ["findings", "impression"]:
        cnt = rep[c].map(count_xxxx)
        S[f"xxxx_{c}"] = {"reports_with_any_pct": pct(int((cnt > 0).sum()), len(rep)), "tokens_per_report": describe(cnt)}
    words = (rep["findings"].map(n_words) + rep["impression"].map(n_words))
    S["words_findings_plus_impression"] = describe(words)

    # ---- MeSH (manual coding) ----
    terms_per = rep["MeSH"].map(split_mesh)
    S["mesh_terms_per_report"] = describe(terms_per.map(len))
    S["reports_mesh_normal_only_pct"] = pct(int(terms_per.map(lambda t: t == ["normal"]).sum()), len(rep))
    term_counts = Counter(t for ts in terms_per for t in ts)
    S["mesh_unique_terms"] = len(term_counts)
    S["mesh_top40"] = term_counts.most_common(40)
    heads, quals = Counter(), Counter()
    for t in term_counts.elements():
        h, q = split_term(t)
        heads[h] += 1
        for x in q:
            quals[x] += 1
    S["mesh_unique_heads"] = len(heads)
    S["mesh_head_top30"] = heads.most_common(30)
    S["mesh_qualifier_top40"] = quals.most_common(40)

    # ---- projections and images ----
    S["projection_counts"] = proj["projection"].value_counts().to_dict()
    per_uid = proj.groupby("uid")["projection"].apply(lambda s: set(s))
    S["uids_with_frontal_pct"] = pct(int(per_uid.map(lambda s: "Frontal" in s).sum()), len(per_uid))
    S["uids_with_frontal_and_lateral_pct"] = pct(int(per_uid.map(lambda s: {"Frontal", "Lateral"} <= s).sum()), len(per_uid))
    S["images_per_uid"] = describe(proj.groupby("uid").size())
    exists = proj["filename"].map(lambda f: (img_dir / f).exists())
    S["image_dir_exists"] = img_dir.exists()
    S["projection_files_missing_on_disk"] = int((~exists).sum())
    on_disk = len(list(img_dir.glob("*.png"))) if img_dir.exists() else 0
    S["png_files_on_disk"] = on_disk
    S["png_on_disk_not_in_projections"] = max(0, on_disk - int(exists.sum()))
    sizes = Counter()
    try:
        from PIL import Image
        files = [f for f, e in zip(proj["filename"], exists) if e]
        random.Random(args.seed).shuffle(files)
        for f in files[: args.image_sample]:
            with Image.open(img_dir / f) as im:
                sizes[f"{im.size[0]}x{im.size[1]} {im.mode}"] += 1
    except ImportError:
        S["image_size_note"] = "Pillow not installed"
    S["image_sizes_sample"] = sizes.most_common(10)

    # ---- sentences and a starter hedge count ----
    sents = [(u, s) for u, f, i in zip(rep["uid"], rep["findings"], rep["impression"]) for s in sentences(f) + sentences(i)]
    S["n_sentences_findings_impression"] = len(sents)
    S["sentences_per_report"] = describe(rep.apply(lambda r: len(sentences(r["findings"])) + len(sentences(r["impression"])), axis=1))
    hs = {}
    for h in STARTER_HEDGES:
        pat = re.compile(r"\b" + re.escape(h) + r"\b", re.I)
        hit = [(u, s) for u, s in sents if pat.search(s)]
        hs[h] = {"sentences": len(hit), "reports": len({u for u, _ in hit})}
    S["starter_hedge_counts"] = dict(sorted(hs.items(), key=lambda kv: -kv[1]["sentences"]))
    any_hit = {u for u, s in sents if any(re.search(r"\b" + re.escape(h) + r"\b", s, re.I) for h in STARTER_HEDGES)}
    S["reports_with_any_starter_hedge"] = len(any_hit)
    S["reports_with_any_starter_hedge_pct"] = pct(len(any_hit), len(rep))

    (out / "m0_summary.json").write_text(json.dumps(S, indent=2, default=str), encoding="utf-8")

    def tbl(rows, head):
        return "| " + " | ".join(head) + " |\n|" + "---|" * len(head) + "\n" + "\n".join("| " + " | ".join(map(str, r)) + " |" for r in rows)

    md = [f"# M0 data summary\n",
          f"* reports: {S['n_reports']} (unique uid {S['n_unique_uid_reports']}); projection rows: {S['n_projection_rows']} (unique uid {S['n_unique_uid_projections']})",
          f"* uids only in reports: {S['uids_in_reports_not_projections']}; only in projections: {S['uids_in_projections_not_reports']}",
          f"* reports without findings AND impression: {S['reports_without_findings_and_impression']}",
          f"* missing % per column: {S['missing_pct']}",
          f"* XXXX in findings: {S['xxxx_findings']['reports_with_any_pct']}% of reports; in impression: {S['xxxx_impression']['reports_with_any_pct']}%",
          f"* MeSH terms per report: {S['mesh_terms_per_report']}; normal-only reports: {S['reports_mesh_normal_only_pct']}%",
          f"* projections: {S['projection_counts']}; uids with a frontal view: {S['uids_with_frontal_pct']}%",
          f"* images listed but missing on disk: {S['projection_files_missing_on_disk']}; sample sizes: {S['image_sizes_sample']}",
          f"* sentences (findings+impression): {S['n_sentences_findings_impression']}; reports with any starter hedge: {S['reports_with_any_starter_hedge']} ({S['reports_with_any_starter_hedge_pct']}%)\n",
          "## MeSH terms (top 40)\n", tbl(S["mesh_top40"], ["term", "reports"]),
          "\n## MeSH qualifiers (top 40)\n", tbl(S["mesh_qualifier_top40"], ["qualifier", "count"]),
          "\n## Starter hedge phrases\n", tbl([(h, v["sentences"], v["reports"]) for h, v in S["starter_hedge_counts"].items()], ["phrase", "sentences", "reports"])]
    (out / "m0_summary.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[:14]))
    print(f"\nWrote {out / 'm0_summary.json'} and {out / 'm0_summary.md'}")


if __name__ == "__main__":
    main()
