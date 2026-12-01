"""M0b: which findings are frequent enough, and what do hedged sentences look like?

    python scripts/peek_hedges.py --data data/iu_xray --out outputs/m0 --n 60

Writes (all under --out, which is git-ignored):
  finding_groups.md   aggregate counts per candidate finding group (safe to share)
  hedge_sample.txt    random sentences containing a starter hedge phrase (REPORT TEXT: private, never commit)
Exploratory only; regex groups and the starter lexicon are replaced by validated versions in M1/M2.
"""
from __future__ import annotations

import argparse
import random
import re
from pathlib import Path

from hedgeometer.io import load_reports, sentences
from hedgeometer.lexicon import FINDING_GROUPS, NEGATION, STARTER_HEDGES

HEDGE_RE = re.compile(r"\b(" + "|".join(re.escape(h) for h in sorted(STARTER_HEDGES, key=len, reverse=True)) + r")\b", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    rep = load_reports(args.data)

    rows = []
    hedged_pool = []
    per_group = {g: dict(mesh=set(), text=set(), pos=set(), neg=set(), hedged=set()) for g in FINDING_GROUPS}
    for uid, mesh, f, i in zip(rep["uid"], rep["MeSH"], rep["findings"], rep["impression"]):
        mesh_l = str(mesh).lower()
        for s in sentences(f) + sentences(i):
            sl = s.lower()
            hedged = bool(HEDGE_RE.search(s))
            if hedged:
                hedged_pool.append((uid, s))
            for g, pat in FINDING_GROUPS.items():
                m = re.search(pat, sl)
                if not m:
                    continue
                d = per_group[g]
                d["text"].add(uid)
                if hedged:
                    d["hedged"].add(uid)
                elif re.search(NEGATION, sl[: m.start() + 1]):
                    d["neg"].add(uid)
                else:
                    d["pos"].add(uid)
        for g, pat in FINDING_GROUPS.items():
            if re.search(pat, mesh_l):
                per_group[g]["mesh"].add(uid)

    md = ["| finding group | reports (MeSH) | reports (text) | text: asserted | text: negated | text: hedged sentence |", "|---|---|---|---|---|---|"]
    for g, d in per_group.items():
        md.append(f"| {g} | {len(d['mesh'])} | {len(d['text'])} | {len(d['pos'])} | {len(d['neg'])} | {len(d['hedged'])} |")
    md.append("\nCounts are reports (a report can fall in several columns). 'negated' is a crude cue (a negation word before the term).")
    (out / "finding_groups.md").write_text("\n".join(md), encoding="utf-8")

    random.Random(args.seed).shuffle(hedged_pool)
    lines = [f"[uid {u}] " + HEDGE_RE.sub(lambda m: "<<" + m.group(0) + ">>", s) for u, s in hedged_pool[: args.n]]
    (out / "hedge_sample.txt").write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(md))
    print(f"\nhedged sentences in total: {len(hedged_pool)}; wrote {out / 'finding_groups.md'} and {out / 'hedge_sample.txt'}")


if __name__ == "__main__":
    main()
