"""Rule-based extraction of finding statements and hedge cues from report sentences (M1, version 1).

For every mention of a finding group in a sentence we decide its polarity:
  negated   an explicit negation scopes over it ("no focal consolidation", "pleural effusion is not seen"),
  hedged    a hedge cue precedes it inside its clause ("probable small effusions"), or it is one side of a
            differential ("atelectasis versus scarring"),
  asserted  otherwise.
A hedge cue that is itself inside a negation ("no findings to suggest pneumonia", "no suspicious nodule")
is NOT a hedge: the finding is negated. Hedge classes are defined on semantic grounds (see CLASSES) and are
fixed before any model output is looked at. Precision/recall are measured in M2 on a hand-annotated sample.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass

import pandas as pd

from .io import sentences

# name -> (regex on lower-cased text, tier). 'main' groups are candidates for H1-H3; 'desc' are descriptive only.
# Descriptive findings (opacity, hyperinflation, congestion) are kept apart from the diagnoses they are hedged
# towards (atelectasis, emphysema, edema): "opacity which may represent atelectasis" asserts the opacity and
# hedges the diagnosis, and merging them would turn that into a conflict.
GROUPS: dict[str, tuple[str, str]] = {
    "cardiomegaly": (r"cardiomegaly|enlarged (?:heart|cardiac)|(?:heart|cardiac (?:silhouette|shadow|size)).{0,30}?enlarg", "main"),
    "effusion": (r"effusion", "main"),
    "atelectasis": (r"atelecta", "main"),
    "consolidation_pneumonia": (r"consolidat|pneumonia|infiltrat|infect", "main"),
    "opacity": (r"opacit|air ?space disease", "main"),
    "nodule_mass": (r"nodul|\bmass(?:es)?\b", "main"),
    "emphysema_copd": (r"emphysema|copd|chronic obstructive|obstructive (?:pulmonary|lung|airways?) disease", "main"),
    "edema": (r"edema", "main"),
    "hyperinflation": (r"hyperinfl|hyperexpan|hyperdisten|air trapping", "desc"),
    "vascular_congestion": (r"congestion", "desc"),
    "pneumothorax": (r"pneumothora", "desc"),
    "granuloma": (r"granulom", "desc"),
    "fracture": (r"fractur", "desc"),
}

# Hedge cue classes (order is irrelevant for matching; the nearest preceding cue wins).
CLASSES: dict[str, str] = {
    "probable": r"\b(?:probable|probably|likely|presumed|presumably)\b",
    "possible": (r"\b(?:possible|possibly|questionable|question of|cannot (?:be )?(?:entirely |completely )?(?:excluded|ruled out|exclude|rule out)"
                 r"|can not (?:be )?(?:excluded|ruled out)|not (?:entirely |completely )?(?:excluded|ruled out))\b|^\s*question\b(?! of)"),
    "modal": r"\b(?:may|might|could)\b",
    "evidence": r"\b(?:suggest(?:s|ed|ing|ive)?|concern(?:ing)? for|suspicious|suspect(?:ed)?|worrisome for|appears? to (?:be|represent)|raises? (?:the )?(?:possibility|concern))\b",
    "compat": r"\b(?:consistent with|compatible with|in keeping with)\b",
    "diff": r"\b(?:versus|vs\.?)(?=\W|$)",
}
CLASS_NAMES = list(CLASSES)

_NEG = re.compile(
    r"\b(?:no(?!\s+(?:significant\s+|interval\s+|appreciable\s+)*(?:change|interval|progress|increase|decrease|worsen|improv))"
    r"|without|negative for|absence of|free of|clear of|not (?:seen|identified|visuali[sz]ed|present|evident|demonstrated))\b")
_POSTNEG = re.compile(r"\s*(?:is|are|was|were|has|have)?\s*(?:not|no longer)\s+(?:been\s+)?(?:seen|identified|visuali[sz]ed|present|evident|demonstrated)|\s*(?:is|are|has)?\s*resolved")
_VERB = re.compile(r"\b(?:is|are|was|were|has|have|had|there|appears?|seen|identified|noted|present|demonstrates?|shows?|visuali[sz]ed|evident|remains?|persists?)\b")
_SPLIT = re.compile(r"([;:,]|\b(?:but|however|although|otherwise)\b)", re.I)
_NONEPI = re.compile(r"\b(?:recommend\w*|consider\w*|further (?:imaging|evaluation|workup|characteri[sz]ation)|helpful|useful|warranted|correlat\w*|if (?:findings|there|clinically|symptoms|indicated)|follow-?up)\b")
_KNOWN = re.compile(r"\b(?:known|prior|previous(?:ly)?|history of|status post|s/p|post-?(?:operative|surgical))\b")

_G = {g: re.compile(p) for g, (p, _) in GROUPS.items()}
_C = {c: re.compile(p) for c, p in CLASSES.items()}


@dataclass
class Statement:
    uid: int
    section: str
    sent_idx: int
    group: str
    polarity: str            # asserted | negated | hedged
    cue_class: str           # '' unless hedged
    cue: str
    flags: str               # ';'-joined: xxxx, recommendation, known_prior, differential


def _clauses(sent: str):
    """Yield (text, hard_break). hard_break=True after ';', ':' or but/however/..., and for the first clause."""
    parts = _SPLIT.split(sent)
    hard = True
    for p in parts:
        if p is None:
            continue
        if _SPLIT.fullmatch(p):
            hard = p in (";", ":") or p.lower() not in (",",)
            continue
        if p.strip():
            yield p, hard
            hard = False


def extract_sentence(uid: int, section: str, idx: int, sent: str) -> list[Statement]:
    out: list[Statement] = []
    sent_flags = set()
    neg_state = False
    for text, hard in _clauses(sent):
        low = text.lower()
        inherited = neg_state and not hard and not _VERB.search(low)
        m_neg = _NEG.search(low)
        neg_from = 0 if inherited else (m_neg.start() if m_neg else None)
        cues = [(c, m.start(), m.end(), m.group(0).strip()) for c, rx in _C.items() for m in rx.finditer(low)]
        has_diff = any(c == "diff" for c, *_ in cues)
        nonepi = bool(_NONEPI.search(sent.lower()))
        known = bool(_KNOWN.search(low))
        for g, rx in _G.items():
            for m in rx.finditer(low):
                s, e = m.start(), m.end()
                flags = set()
                if neg_from is not None and s >= neg_from:
                    out.append(Statement(uid, section, idx, g, "negated", "", "", "xxxx" if "xxxx" in low else ""))
                    continue
                if _POSTNEG.match(low, e) or _POSTNEG.match(low, e + 0):
                    out.append(Statement(uid, section, idx, g, "negated", "", "", "xxxx" if "xxxx" in low else ""))
                    continue
                before = [c for c in cues if c[2] <= s]
                if before:
                    c = max(before, key=lambda c: c[2])
                    cls, cs, cue = c[0], c[1], c[3]
                    # a differential keeps the earlier cue's class if there is one
                    if cls == "diff":
                        earlier = [x for x in before if x[0] != "diff"]
                        if earlier:
                            c2 = max(earlier, key=lambda c: c[2]); cls, cs, cue = c2[0], c2[1], c2[3]
                        flags.add("differential")
                    if "xxxx" in low[cs:e]:
                        flags.add("xxxx")
                    if nonepi:
                        flags.add("recommendation")
                    if known:
                        flags.add("known_prior")
                    if has_diff:
                        flags.add("differential")
                    out.append(Statement(uid, section, idx, g, "hedged", cls, cue, ";".join(sorted(flags))))
                elif has_diff:
                    d = [c for c in cues if c[0] == "diff"][0]
                    flags.add("differential")
                    if "xxxx" in low:
                        flags.add("xxxx")
                    if nonepi:
                        flags.add("recommendation")
                    out.append(Statement(uid, section, idx, g, "hedged", "diff", d[3], ";".join(sorted(flags))))
                else:
                    out.append(Statement(uid, section, idx, g, "asserted", "", "", "xxxx" if "xxxx" in low else ""))
        neg_state = neg_from is not None
    return out


def extract_report(uid: int, findings, impression) -> list[Statement]:
    res = []
    for section, text in (("findings", findings), ("impression", impression)):
        for i, s in enumerate(sentences(text)):
            res.extend(extract_sentence(uid, section, i, s))
    return res


def extract_all(rep: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for uid, f, i in zip(rep["uid"], rep["findings"], rep["impression"]):
        rows += [asdict(s) for s in extract_report(int(uid), f, i)]
    cols = [f for f in Statement.__dataclass_fields__]
    return pd.DataFrame(rows, columns=cols)


def report_status(st: pd.DataFrame) -> pd.DataFrame:
    """One row per (uid, group): asserted | negated | hedged | conflict, hedge class (or 'mixed'), flags, eligibility."""
    if st.empty:
        return pd.DataFrame(columns=["uid", "group", "tier", "status", "hedge_class", "flags", "eligible", "n_statements"])
    rows = []
    for (uid, g), d in st.groupby(["uid", "group"]):
        pol = set(d["polarity"])
        status = next(iter(pol)) if len(pol) == 1 else "conflict"
        classes = set(d.loc[d["polarity"] == "hedged", "cue_class"])
        hc = (next(iter(classes)) if len(classes) == 1 else "mixed") if classes else ""
        flags = set(";".join(d.loc[d["polarity"] == "hedged", "flags"]).split(";")) - {""}
        eligible = status == "hedged" and hc != "mixed" and not (flags & {"xxxx", "recommendation"})
        rows.append(dict(uid=uid, group=g, tier=GROUPS[g][1], status=status, hedge_class=hc, flags=";".join(sorted(flags)),
                         eligible=bool(eligible), n_statements=len(d)))
    return pd.DataFrame(rows)


def mesh_coded(mesh_value, group: str) -> bool:
    return bool(_G[group].search(str(mesh_value).lower()))
