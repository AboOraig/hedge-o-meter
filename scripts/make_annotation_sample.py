"""M2 (step 1): a stratified sample of extractor decisions for hand annotation.

    python scripts/make_annotation_sample.py --data data/iu_xray --m1 outputs/m1 --out annotations/m2_sample.csv

The file contains REPORT SENTENCES. Keep it private (annotations/ is git-ignored); never commit or publish it.
Rows: 120 auto-hedged (balanced over cue classes), 40 auto-negated, 40 auto-asserted (to find missed hedges).
You fill human_polarity (asserted|negated|hedged|none) and human_class (probable|possible|modal|evidence|compat|diff|none).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from hedgeometer.io import load_reports, sentences


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--m1", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n-hedged", type=int, default=120)
    ap.add_argument("--n-negated", type=int, default=40)
    ap.add_argument("--n-asserted", type=int, default=40)
    args = ap.parse_args()
    st = pd.read_csv(Path(args.m1) / "statements.csv", keep_default_na=False)
    main_groups = st[st["group"].isin(["cardiomegaly", "effusion", "atelectasis", "consolidation_pneumonia", "opacity", "nodule_mass", "emphysema_copd", "edema"])]
    rng = args.seed
    h = main_groups[main_groups["polarity"] == "hedged"]
    per = max(1, args.n_hedged // max(1, h["cue_class"].nunique()))
    parts = [g.sample(min(len(g), per), random_state=rng) for _, g in h.groupby("cue_class")]
    parts.append(main_groups[main_groups["polarity"] == "negated"].sample(args.n_negated, random_state=rng))
    parts.append(main_groups[main_groups["polarity"] == "asserted"].sample(args.n_asserted, random_state=rng))
    smp = pd.concat(parts).drop_duplicates(["uid", "section", "sent_idx", "group"])
    rep = load_reports(args.data).set_index("uid")
    text = []
    for r in smp.itertuples():
        text.append(sentences(rep.loc[r.uid, "findings" if r.section == "findings" else "impression"])[r.sent_idx])
    smp = smp.assign(sentence=text).rename(columns={"polarity": "auto_polarity", "cue_class": "auto_class", "flags": "auto_flags", "cue": "auto_cue"})
    smp["human_polarity"] = ""
    smp["human_class"] = ""
    smp["human_note"] = ""
    smp = smp.sample(frac=1, random_state=rng)  # shuffle so the annotator is blind to strata order
    out = Path(args.out); out.parent.mkdir(parents=True, exist_ok=True)
    smp[["uid", "section", "sent_idx", "sentence", "group", "auto_polarity", "auto_class", "auto_cue", "auto_flags", "human_polarity", "human_class", "human_note"]].to_csv(out, index=False)
    print(f"wrote {len(smp)} rows to {out}")


if __name__ == "__main__":
    main()
